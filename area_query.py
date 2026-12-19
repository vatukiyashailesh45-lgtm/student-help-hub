"""Area search and content management for the Student Help Hub."""
import math
from datetime import date
from urllib.parse import urlencode

from flask import abort, flash, jsonify, redirect, render_template, request, session, url_for


def distance_km(lat1, lon1, lat2, lon2):
    """Straight-line distance between two points on the earth."""
    a, b = math.radians(lat1), math.radians(lat2)
    dlat, dlon = b - a, math.radians(lon2 - lon1)
    h = math.sin(dlat / 2) ** 2 + math.cos(a) * math.cos(b) * math.sin(dlon / 2) ** 2
    return 6371 * 2 * math.asin(min(1, math.sqrt(h)))


def normal(value):
    return " ".join(str(value or "").casefold().split())


def map_link(address):
    return "https://www.google.com/maps/search/?" + urlencode({"api": 1, "query": address})


def directions(origin, destination):
    return "https://www.google.com/maps/dir/?" + urlencode(
        {"api": 1, "origin": origin, "destination": destination}
    )


TABLES = {"area": "search_areas", "college": "colleges", "hostel": "hostels",
          "transport": "transport", "service": "facilities"}
FIELDS = {
    "area": ("name", "aliases", "address", "source"),
    "college": ("name", "type", "area", "address", "phone", "website", "description", "source"),
    "hostel": ("name", "area", "address", "phone", "website", "suitability", "rent", "deposit",
               "rooms", "food", "laundry", "wifi", "facilities", "admission", "rules", "availability", "notes", "source"),
    "transport": ("provider", "origin", "destination", "mode", "stops", "days", "timings", "fare",
                  "availability", "contact", "source"),
    "service": ("name", "category", "area", "address", "phone", "details", "source"),
}


def init_area_tables(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS search_areas (
      id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, aliases TEXT,
      address TEXT, source TEXT, status TEXT DEFAULT 'approved', verified_at TEXT);
    CREATE TABLE IF NOT EXISTS place_coordinates (
      kind TEXT NOT NULL, item_id INTEGER NOT NULL, latitude REAL NOT NULL,
      longitude REAL NOT NULL, source TEXT NOT NULL, precision_note TEXT,
      PRIMARY KEY(kind,item_id));
    """)
    for table, columns in {
        "hostels": ("wifi",), "transport": ("status", "verified_at"),
        "facilities": ("updated_at", "verified_at")
    }.items():
        existing = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
        for column in columns:
            if column not in existing:
                default = " DEFAULT 'approved'" if column == "status" else ""
                db.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT{default}")
    names = ("Ghogha Circle", "Kaliyabid", "Waghawadi Road", "Chitra", "Nilambaug", "Takhteshwar")
    for name in names:
        db.execute("INSERT OR IGNORE INTO search_areas(name) VALUES(?)", (name,))
    if not db.execute("SELECT 1 FROM app_settings WHERE key='area_services_seeded'").fetchone():
        if not db.execute("SELECT 1 FROM facilities WHERE lower(name) LIKE '%sir t%hospital%'").fetchone():
            db.execute("INSERT INTO facilities(name,category,area,address,phone,source,details,status,verified_at,updated_at) "
                       "VALUES(?,?,?,?,?,?,?,'approved',?,?)",
                       ("Sir T General Hospital", "Medical facility", "Jail Road",
                        "Sir T General Hospital, Jail Road, Bhavnagar", "+91 278 2423250",
                        "https://bhavnagar.nic.in/public-utility-category/hospitals/",
                        "District directory lists this hospital. Contact it for current service information.",
                        date.today().isoformat(), date.today().isoformat()))
        db.execute("INSERT INTO app_settings(key,value) VALUES('area_services_seeded','yes')")
    for table in ("colleges", "hostels", "facilities"):
        for row in db.execute(f"SELECT DISTINCT area FROM {table} WHERE area IS NOT NULL AND trim(area)<>''"):
            db.execute("INSERT OR IGNORE INTO search_areas(name) VALUES(?)", (row[0].strip(),))
    if not db.execute("SELECT 1 FROM app_settings WHERE key='area_points_seeded'").fetchone():
        # Reuse the mapped points already documented on the transport page.
        # These are campus reference points, not surveyed hostel entrances.
        points = [
            ("college", "Shantilal Shah Engineering College", 21.704302, 72.126313,
             "https://bmcgujarat.com/media/suaomu5h/bas-stop-3.pdf#page=147", "Campus bus stop"),
            ("hostel", "Shantilal Shah Engineering College boys hostel", 21.704302, 72.126313,
             "https://bmcgujarat.com/media/suaomu5h/bas-stop-3.pdf#page=147", "Campus bus stop; hostel entrance not mapped"),
            ("college", "Samaldas Arts College", 21.75678, 72.14214,
             "https://www.openstreetmap.org/?mlat=21.75678&mlon=72.14214#map=17/21.75678/72.14214", "Mapped college location"),
        ]
        for kind, name, lat, lon, source, note in points:
            table = TABLES[kind]
            row = db.execute(f"SELECT id,area FROM {table} WHERE lower(name)=lower(?)", (name,)).fetchone()
            if row:
                db.execute("INSERT OR IGNORE INTO place_coordinates VALUES(?,?,?,?,?,?)",
                           (kind, row["id"], lat, lon, source, note))
                area = db.execute("SELECT id FROM search_areas WHERE name=? COLLATE NOCASE", (row["area"],)).fetchone()
                if area and kind == "college":
                    db.execute("INSERT OR IGNORE INTO place_coordinates VALUES(?,?,?,?,?,?)",
                               ("area", area["id"], lat, lon, source, "Reference point: " + name))
        db.execute("INSERT INTO app_settings(key,value) VALUES('area_points_seeded','yes')")
    if not db.execute("SELECT 1 FROM app_settings WHERE key='area_aliases_seeded'").fetchone():
        for name, alias in {
            "Ghogha Circle": "ઘોઘા સર્કલ", "Kaliyabid": "કાળિયાબીડ",
            "Waghawadi Road": "વાઘાવાડી રોડ", "Chitra": "ચિત્રા",
            "Nilambaug": "નીલમબાગ", "Takhteshwar": "તખ્તેશ્વર", "Sidsar": "સિદસર"
        }.items():
            db.execute("UPDATE search_areas SET aliases=? WHERE name=? COLLATE NOCASE AND (aliases IS NULL OR aliases='')",
                       (alias, name))
        db.execute("INSERT INTO app_settings(key,value) VALUES('area_aliases_seeded','yes')")
    db.commit()


def register_area_query(app, get_db, admin_required):
    @app.route("/explore-area")
    def explore_area():
        db = get_db()
        query = request.args.get("area", "").strip()[:150]
        category = request.args.get("category", "all")
        if category not in ("all", "college", "hostel", "transport", "service"):
            category = "all"
        sort = request.args.get("sort", "relevance")
        if sort not in ("relevance", "distance", "name"):
            sort = "relevance"
        areas = db.execute("SELECT * FROM search_areas WHERE status='approved' ORDER BY name").fetchall()
        coordinates = {(r["kind"], r["item_id"]): dict(r) for r in db.execute("SELECT * FROM place_coordinates")}
        exact = [a for a in areas if normal(query) in
                 [normal(a["name"])] + [normal(s) for s in (a["aliases"] or "").split(",") if s.strip()]]
        partial = [a for a in areas if normal(query) and any(
            normal(query) in normal(s) for s in (a["name"], a["aliases"]) if s)]
        matched_area = exact[0] if len(exact) == 1 else partial[0] if len(partial) == 1 else None
        origin = coordinates.get(("area", matched_area["id"])) if matched_area else None
        groups = {kind: [] for kind in ("college", "hostel", "transport", "service")}
        transport_rows = db.execute("SELECT * FROM transport WHERE status='approved'").fetchall()
        nearby_areas = []
        if origin:
            for area in areas:
                point = coordinates.get(("area", area["id"]))
                if point and area["id"] != matched_area["id"]:
                    d = distance_km(origin["latitude"], origin["longitude"], point["latitude"], point["longitude"])
                    nearby_areas.append((d, area["name"]))
            nearby_areas.sort()
        aliases = [query] if query else []
        for area in ([matched_area] if matched_area else partial):
            aliases += [area["name"]] + [s.strip() for s in (area["aliases"] or "").split(",") if s.strip()]
        terms = [normal(s) for s in aliases if normal(s)]
        if query:
            for kind, table in TABLES.items():
                if kind == "area":
                    continue
                rows = db.execute(f"SELECT * FROM {table} WHERE status='approved'").fetchall()
                for row in rows:
                    item = dict(row)
                    name = item.get("name") or item.get("provider") or ""
                    fields = ("name", "provider", "area", "address", "origin", "destination", "stops", "category")
                    haystack = " ".join(normal(item.get(f)) for f in fields)
                    matched = any(term in haystack for term in terms)
                    point = coordinates.get((kind, item["id"]))
                    distance = distance_km(origin["latitude"], origin["longitude"],
                                           point["latitude"], point["longitude"]) if origin and point else None
                    if not matched and (distance is None or distance > 3):
                        continue
                    item.update(kind=kind, display_name=name, distance=distance, point=point,
                                nearby=not matched, map_url=map_link(item.get("address") or name + " Bhavnagar"))
                    item["directions_url"] = directions(query + ", Bhavnagar", item.get("address") or name + " Bhavnagar")
                    if kind == "college":
                        item["courses"] = [dict(c) for c in db.execute(
                            "SELECT name,fee,fee_period,course_source FROM courses WHERE college_id=? ORDER BY name", (item["id"],))]
                        stop_names = [name]
                        if name == "Shantilal Shah Engineering College":
                            stop_names.append("Shantilal Shah College")
                        if name == "Samaldas Arts College":
                            stop_names.append("Samaldas College")
                        item["transport_mentions"] = [
                            {"provider": r["provider"], "source": r["source"]} for r in transport_rows
                            if any(normal(stop) in normal(r["stops"]) for stop in stop_names if stop)
                        ]
                    groups[kind].append(item)
            for items in groups.values():
                items.sort(key=lambda x: (
                    (x["distance"] is None, x["distance"] or 0) if sort == "distance" else
                    (x["nearby"],) if sort == "relevance" else (),
                    normal(x["display_name"])))
        counts = {k: len(v) for k, v in groups.items()}
        visible = groups if category == "all" else {category: groups[category]}
        markers = []
        if origin:
            markers.append({"name": matched_area["name"], "kind": "area", "lat": origin["latitude"],
                            "lon": origin["longitude"], "note": origin["precision_note"] or ""})
        for items in visible.values():
            for item in items:
                if item["point"]:
                    p = item["point"]
                    markers.append({"name": item["display_name"], "kind": item["kind"], "lat": p["latitude"],
                                    "lon": p["longitude"], "note": p["precision_note"] or "",
                                    "url": item["map_url"]})
        return render_template("area_query.html", query=query, areas=areas, category=category, sort=sort,
                               groups=visible, counts=counts, markers=markers, origin=origin,
                               nearby_areas=nearby_areas[:5], suggestions=[a["name"] for a in areas if a not in exact][:6])

    @app.route("/admin/area-content", methods=["GET", "POST"])
    @admin_required
    def area_content():
        db = get_db()
        kind = request.values.get("kind", "area")
        if kind not in TABLES:
            abort(404)
        table = TABLES[kind]
        raw_id = request.values.get("id", "")
        try:
            item_id = int(raw_id) if raw_id else None
        except ValueError:
            abort(400)
        row = db.execute(f"SELECT * FROM {table} WHERE id=?", (item_id,)).fetchone() if item_id else None
        if item_id and not row:
            abort(404)
        point = db.execute("SELECT * FROM place_coordinates WHERE kind=? AND item_id=?", (kind, item_id)).fetchone() if row else None
        if request.method == "POST":
            action = request.form.get("action", "save")
            if action == "deactivate":
                if not row:
                    abort(404)
                db.execute(f"UPDATE {table} SET status='inactive' WHERE id=?", (item_id,))
                db.commit()
                flash("Listing deactivated.", "success")
                return redirect(url_for("area_content", kind=kind))
            if action != "save":
                abort(400)
            values = {field: request.form.get(field, "").strip()[:4000] for field in FIELDS[kind]}
            title = "provider" if kind == "transport" else "name"
            if not values[title] or (kind in ("college", "hostel", "service") and not values["area"]):
                flash("Enter a name and, for places, an area.", "error")
            elif db.execute(f"SELECT 1 FROM {table} WHERE lower(trim({title}))=lower(trim(?)) AND id<>?",
                            (values[title], item_id or 0)).fetchone():
                flash("A listing with that name already exists. Edit it instead.", "error")
            else:
                lat, lon = request.form.get("latitude", "").strip(), request.form.get("longitude", "").strip()
                coord_source = request.form.get("coordinate_source", "").strip()
                valid_point = True
                if lat or lon:
                    try:
                        lat, lon = float(lat), float(lon)
                        valid_point = -90 <= lat <= 90 and -180 <= lon <= 180 and bool(coord_source)
                    except ValueError:
                        valid_point = False
                verified = request.form.get("verified") == "yes"
                if not valid_point or (verified and not values["source"]):
                    flash("Provide valid coordinates with a location source, and a source for verified listings.", "error")
                else:
                    values["status"] = "approved"
                    values["verified_at"] = date.today().isoformat() if verified else None
                    if kind != "area":
                        values["updated_at"] = date.today().isoformat()
                    if row:
                        db.execute(f"UPDATE {table} SET " + ",".join(f"{f}=?" for f in values) + " WHERE id=?",
                                   (*values.values(), item_id))
                    else:
                        cur = db.execute(f"INSERT INTO {table} (" + ",".join(values) + ") VALUES (" +
                                         ",".join("?" for _ in values) + ")", tuple(values.values()))
                        item_id = cur.lastrowid
                    if lat and lon:
                        db.execute("INSERT INTO place_coordinates(kind,item_id,latitude,longitude,source,precision_note) "
                                   "VALUES(?,?,?,?,?,?) ON CONFLICT(kind,item_id) DO UPDATE SET latitude=excluded.latitude,"
                                   "longitude=excluded.longitude,source=excluded.source,precision_note=excluded.precision_note",
                                   (kind, item_id, lat, lon, coord_source, request.form.get("precision_note", "")[:300]))
                    else:
                        db.execute("DELETE FROM place_coordinates WHERE kind=? AND item_id=?", (kind, item_id))
                    db.execute("INSERT INTO audit_log(admin_id,action,item_type,item_id) VALUES(?,?,?,?)",
                               (session["user_id"], "updated" if row else "created", kind, item_id))
                    db.commit()
                    flash("Area content saved.", "success")
                    return redirect(url_for("area_content", kind=kind))
        items = db.execute(f"SELECT * FROM {table} ORDER BY " + ("provider" if kind == "transport" else "name")).fetchall()
        return render_template("area_content.html", kind=kind, kinds=TABLES, fields=FIELDS[kind],
                               items=items, item=row, point=point)

    @app.route("/admin/area-courses/<int:college_id>", methods=["GET", "POST"])
    @admin_required
    def area_courses(college_id):
        db = get_db()
        college = db.execute("SELECT id,name FROM colleges WHERE id=?", (college_id,)).fetchone()
        if not college:
            abort(404)
        fields = ("name", "eligibility", "duration", "intake", "fee", "fee_period", "academic_year", "course_source")
        if request.method == "POST":
            raw_id = request.form.get("course_id", "")
            try:
                course_id = int(raw_id) if raw_id else None
            except ValueError:
                abort(400)
            if course_id and not db.execute("SELECT 1 FROM courses WHERE id=? AND college_id=?",
                                            (course_id, college_id)).fetchone():
                abort(404)
            if request.form.get("action") == "remove" and course_id:
                db.execute("DELETE FROM courses WHERE id=? AND college_id=?", (course_id, college_id))
            else:
                values = [request.form.get(field, "").strip()[:1000] for field in fields]
                if not values[0]:
                    flash("Enter a course name.", "error")
                    return redirect(url_for("area_courses", college_id=college_id))
                if db.execute("SELECT 1 FROM courses WHERE college_id=? AND lower(trim(name))=lower(trim(?)) AND id<>?",
                              (college_id, values[0], course_id or 0)).fetchone():
                    flash("That course is already listed.", "error")
                    return redirect(url_for("area_courses", college_id=college_id))
                if course_id:
                    db.execute("UPDATE courses SET " + ",".join(f"{f}=?" for f in fields) + " WHERE id=? AND college_id=?",
                               (*values, course_id, college_id))
                else:
                    db.execute("INSERT INTO courses(college_id," + ",".join(fields) + ") VALUES(" +
                               ",".join("?" for _ in range(len(fields) + 1)) + ")", (college_id, *values))
            db.commit()
            flash("Course list updated.", "success")
            return redirect(url_for("area_courses", college_id=college_id))
        courses = db.execute("SELECT * FROM courses WHERE college_id=? ORDER BY name", (college_id,)).fetchall()
        return render_template("area_courses.html", college=college, courses=courses, fields=fields)
