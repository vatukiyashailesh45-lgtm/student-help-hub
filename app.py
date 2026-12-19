"""Bhavnagar Student Help Hub: small, beginner-friendly Flask application."""
import os
import secrets
import sqlite3
from datetime import date, datetime
from functools import wraps
from urllib.parse import quote

from flask import Flask, abort, flash, g, jsonify, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "instance", "student_help_hub.sqlite3"))
app = Flask(__name__)
app.config.update(SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-this-key"), SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SAMESITE="Lax", WTF_CSRF_TIME_LIMIT=3600)
CSRFProtect(app)

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
 password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'student', language TEXT DEFAULT 'en', created_at TEXT DEFAULT CURRENT_TIMESTAMP,
 referral_code TEXT UNIQUE, referred_by INTEGER REFERENCES users(id));
CREATE TABLE IF NOT EXISTS colleges(id INTEGER PRIMARY KEY, name TEXT NOT NULL, type TEXT, description TEXT, area TEXT,
 address TEXT, phone TEXT, website TEXT, suitability TEXT DEFAULT 'Not specified', source TEXT, image_url TEXT, image_source TEXT, updated_at TEXT,
 verified_at TEXT, status TEXT DEFAULT 'approved');
CREATE TABLE IF NOT EXISTS courses(id INTEGER PRIMARY KEY, college_id INTEGER NOT NULL REFERENCES colleges(id) ON DELETE CASCADE,
 name TEXT NOT NULL, eligibility TEXT, fee TEXT DEFAULT 'Not provided', fee_period TEXT DEFAULT 'Not provided', academic_year TEXT,
 duration TEXT, intake TEXT, course_source TEXT);
CREATE TABLE IF NOT EXISTS hostels(id INTEGER PRIMARY KEY, name TEXT NOT NULL, area TEXT, address TEXT, phone TEXT,
 website TEXT, suitability TEXT DEFAULT 'Not specified', rent TEXT DEFAULT 'Not provided', deposit TEXT DEFAULT 'Not provided',
 rooms TEXT DEFAULT 'Not provided', food TEXT DEFAULT 'Not provided', laundry TEXT DEFAULT 'Not provided',
 availability TEXT DEFAULT 'Not confirmed', notes TEXT, facilities TEXT, admission TEXT, rules TEXT, image_url TEXT,
 image_source TEXT, source TEXT, updated_at TEXT, verified_at TEXT, status TEXT DEFAULT 'approved');
CREATE TABLE IF NOT EXISTS transport(id INTEGER PRIMARY KEY, provider TEXT NOT NULL, origin TEXT, destination TEXT,
 mode TEXT DEFAULT 'Not provided', stops TEXT DEFAULT 'Not provided', days TEXT DEFAULT 'Not provided', timings TEXT DEFAULT 'Not provided',
 fare TEXT DEFAULT 'Not provided', availability TEXT DEFAULT 'Not confirmed', contact TEXT, source TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS tutors(id INTEGER PRIMARY KEY, name TEXT NOT NULL, subjects TEXT, mode TEXT, area TEXT,
 fees TEXT DEFAULT 'Not provided', contact TEXT, source TEXT, status TEXT DEFAULT 'approved');
CREATE TABLE IF NOT EXISTS resources(id INTEGER PRIMARY KEY, title TEXT NOT NULL, subject TEXT, course TEXT, semester TEXT,
 url TEXT, rights_confirmed INTEGER DEFAULT 0, status TEXT DEFAULT 'approved', details TEXT);
CREATE TABLE IF NOT EXISTS deadlines(id INTEGER PRIMARY KEY, title TEXT NOT NULL, provider TEXT, eligibility TEXT,
 opening_date TEXT, closing_date TEXT, official_url TEXT, documents TEXT, source TEXT, verified_at TEXT, status TEXT DEFAULT 'approved', benefits TEXT);
CREATE TABLE IF NOT EXISTS facilities(id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT, area TEXT,
 address TEXT, phone TEXT, source TEXT, status TEXT DEFAULT 'approved', details TEXT);
CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id), target_type TEXT,
 target_id INTEGER, rating INTEGER, body TEXT, status TEXT DEFAULT 'pending', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS favourites(user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, target_type TEXT, target_id INTEGER,
 PRIMARY KEY(user_id,target_type,target_id));
CREATE TABLE IF NOT EXISTS submissions(id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id), kind TEXT,
 name TEXT NOT NULL, details TEXT NOT NULL, status TEXT DEFAULT 'pending', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS contacts(id INTEGER PRIMARY KEY, name TEXT NOT NULL, method TEXT, subject TEXT, message TEXT NOT NULL,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP, status TEXT NOT NULL DEFAULT 'new');
CREATE TABLE IF NOT EXISTS audit_log(id INTEGER PRIMARY KEY, admin_id INTEGER REFERENCES users(id), action TEXT, item_type TEXT,
 item_id INTEGER, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS referrals(id INTEGER PRIMARY KEY, referrer_id INTEGER NOT NULL REFERENCES users(id), referred_user_id INTEGER NOT NULL UNIQUE REFERENCES users(id),
 code TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS user_preferences(user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
 scholarship_reminders INTEGER NOT NULL DEFAULT 1, listing_updates INTEGER NOT NULL DEFAULT 1, updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS app_settings(key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS idx_college_area ON colleges(area); CREATE INDEX IF NOT EXISTS idx_hostel_area ON hostels(area);
CREATE INDEX IF NOT EXISTS idx_course_college ON courses(college_id); CREATE INDEX IF NOT EXISTS idx_deadline_date ON deadlines(closing_date);
"""

def get_db():
    if "db" not in g:
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db

@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None: db.close()

def init_db():
    db = get_db(); db.executescript(SCHEMA)
    contact_columns = {row[1] for row in db.execute("PRAGMA table_info(contacts)")}
    if "status" not in contact_columns: db.execute("ALTER TABLE contacts ADD COLUMN status TEXT NOT NULL DEFAULT 'new'")
    course_columns = {row[1] for row in db.execute("PRAGMA table_info(courses)")}
    for column in ("duration", "intake", "course_source"):
        if column not in course_columns: db.execute(f"ALTER TABLE courses ADD COLUMN {column} TEXT")
    college_columns = {row[1] for row in db.execute("PRAGMA table_info(colleges)")}
    for column in ("image_url", "image_source"):
        if column not in college_columns: db.execute(f"ALTER TABLE colleges ADD COLUMN {column} TEXT")
    hostel_columns = {row[1] for row in db.execute("PRAGMA table_info(hostels)")}
    for column in ("facilities", "admission", "rules", "image_url", "image_source"):
        if column not in hostel_columns: db.execute(f"ALTER TABLE hostels ADD COLUMN {column} TEXT")
    deadline_columns = {row[1] for row in db.execute("PRAGMA table_info(deadlines)")}
    if "benefits" not in deadline_columns: db.execute("ALTER TABLE deadlines ADD COLUMN benefits TEXT")
    for table, column in (("resources", "details"), ("facilities", "details")):
        columns = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
        if column not in columns: db.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT")
    user_columns = {row[1] for row in db.execute("PRAGMA table_info(users)")}
    if "referral_code" not in user_columns: db.execute("ALTER TABLE users ADD COLUMN referral_code TEXT")
    if "referred_by" not in user_columns: db.execute("ALTER TABLE users ADD COLUMN referred_by INTEGER REFERENCES users(id)")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_referral_code ON users(referral_code)")
    for user in db.execute("SELECT id FROM users WHERE referral_code IS NULL OR referral_code='' ").fetchall():
        db.execute("UPDATE users SET referral_code=? WHERE id=?", ("BH" + secrets.token_hex(4).upper(), user["id"]))
    db.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('referral_reward_type',''),('referral_reward_value','')")
    # Seed the catalogue once so later administrator edits survive restarts.
    if db.execute("SELECT 1 FROM app_settings WHERE key='catalogue_seeded'").fetchone() or db.execute("SELECT 1 FROM colleges LIMIT 1").fetchone():
        db.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('catalogue_seeded','yes')")
        init_area_tables(db)
        db.commit()
        return
    if db.execute("SELECT COUNT(*) FROM colleges").fetchone()[0] == 0:
        today = date.today().isoformat()
        colleges = [
          ("Maharaja Krishnakumarsinhji Bhavnagar University", "State university", "Bhavnagar's public university, with teaching departments and affiliated colleges. Check the official site for current programmes and admission notices.", "Gaurishanker Lake Road", "Gaurishanker Lake Road, Bhavnagar 364001", "0278-2511565", "https://www.mkbhavuni.edu.in/mkbhavuniweb/", "Not specified", "https://bhavnagar.nic.in/public-utility/colleges-universities/"),
          ("Government Engineering College, Bhavnagar", "Government engineering college", "Offers undergraduate engineering programmes. Confirm current branches, eligibility and admissions on the college site.", "Vidyanagar", "Vidyanagar, Bhavnagar 364002", "0278-2525354", "https://gecbhavnagar.ac.in/", "Not specified", "https://gecbhavnagar.ac.in/aboutcollege/aboutcollege"),
          ("Government Medical College, Bhavnagar", "Government medical college", "Medical education and teaching hospital in Bhavnagar. Check the official site for current courses and admission information.", "Jail Road", "Jail Road, Bhavnagar", "Not provided", "https://www.gmcbhavnagar.edu.in/", "Not specified", "https://www.gmcbhavnagar.edu.in/"),
          ("Shantilal Shah Engineering College", "Government engineering college", "Government engineering college at Sidsar. The official site lists engineering programmes and a boys hostel. Check directly for current admissions, fees and hostel vacancies.", "Sidsar", "New Sidsar Campus, Post Vartej, Sidsar, Bhavnagar 364060", "+91 63519 63332", "https://www.ssgec.ac.in/", "Not specified", "https://www.ssgec.ac.in/Courses.php"),
          ("Samaldas Arts College", "Arts college", "Arts and humanities college at Mahatma Gandhi Campus. Visit the official site for current programmes, notices and admission details.", "Waghawadi Road", "Mahatma Gandhi Campus, Waghawadi Road, Hill Drive, Bhavnagar 364001", "0278-2564890", "https://www.samaldasartscollege.org/", "Not specified", "https://www.samaldasartscollege.org/"),
          ("Gyanmanjari Innovative University", "Private university", "University in Bhavnagar. Visit the official website to confirm courses, fees, admission and accommodation details.", "Sidsar Campus", "Bhavnagar, Gujarat", "Not provided", "https://www.gmiu.edu.in/", "Not specified", "https://www.gmiu.edu.in/")]
        for c in colleges: db.execute("INSERT INTO colleges(name,type,description,area,address,phone,website,suitability,source,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)", (*c,today))
        hostels = [
          ("Government Medical College hostels", "Jail Road", "Government Medical College campus, Bhavnagar", "0278-2424500", "https://www.gmcbhavnagar.edu.in/hostel-layout.php", "Boys and girls (separate accommodation)", "Not provided", "Not provided", "Room details depend on student category; see official layout", "Mess reported for undergraduate hostels; confirm current arrangements", "Not provided", "Not confirmed", "Official hostel layout and information booklet; contact the college for current admission and charges.", "https://www.gmcbhavnagar.edu.in/hostel-layout.php"),
          ("Government boys hostel (college level)", "Talaja Road", "Plot No. 26, Shivam-Ratan, near Dukhishyam Bapa Circle, Bhavnagar", "Not provided", "https://sje.gujarat.gov.in/ddcw/Government-Hostels?lang=English", "Boys", "Not provided", "Not provided", "Not provided", "Not provided", "Not provided", "Not confirmed", "Government directory listing; eligibility, admission and present availability must be confirmed.", "https://sje.gujarat.gov.in/ddcw/Government-Hostels?lang=English"),
          ("Government girls hostel", "Talaja Road", "Plot No. 255/A, Suryadeep Complex, opposite Ram Mantra Temple, Bhavnagar", "Not provided", "https://sje.gujarat.gov.in/ddcw/Government-Hostels?lang=English", "Girls", "Not provided", "Not provided", "Not provided", "Not provided", "Not provided", "Not confirmed", "Government directory listing; eligibility, admission and present availability must be confirmed.", "https://sje.gujarat.gov.in/ddcw/Government-Hostels?lang=English"),
          ("SNK Girls' College Hostel", "Kalanala", "SNK campus, Bhavnagar", "Not provided", "https://snkkv.com/detail/page/38/hostel", "Girls", "Not provided", "Not provided", "Not provided", "Not provided", "Not provided", "Not confirmed", "The institution describes hostel accommodation; contact it for eligibility, vacancies and charges.", "https://snkkv.com/detail/page/38/hostel")]
        for h in hostels: db.execute("INSERT INTO hostels(name,area,address,phone,website,suitability,rent,deposit,rooms,food,laundry,availability,notes,source,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (*h,today))
        db.execute("INSERT INTO facilities(name,category,area,address,source) VALUES(?,?,?,?,?)", ("Maharaja Krishnakumarsinhji Bhavnagar University", "University", "Gaurishanker Lake Road", "Bhavnagar 364001", "https://bhavnagar.nic.in/public-utility/colleges-universities/"))

    # Add newly curated records to databases created by earlier versions too.
    seed_colleges = [
        ("Sir P.P. Institute of Science", "University science college", "Science programmes at Mahatma Gandhi Campus. Check the official site for current subjects, eligibility and admission notices.", "Mahatma Gandhi Campus", "Gijubhai Badheka Marg, Mahatma Gandhi Campus, Bhavnagar 364002", "0278-2563952", "https://sirppscience.edu.in/college_new/", "https://gcas.gujgov.edu.in/CMSFORMS/EBrochureDetails.aspx?collegeId=U5nWyUwjy31me71VQD7g8Q%3D%3D"),
        ("Parekh Colleges, Mahuva", "College group", "A local higher-education group in Mahuva. Its official site lists eight constituent colleges and more than 20 degree pathways across subjects. Check the specific college page for course, fee and eligibility details.", "Mahuva", "Shree Parekh College Campus, Gayatri Nagar Road, Mahuva 364290, Bhavnagar district", "02844-228332", "https://www.sbpedutrust.org/", "https://www.sbpedutrust.org/"),
        ("Shree Swaminarayan College of Computer Science", "Computer science college", "Located at Gurukul Campus in Sardarnagar, this co-educational college is affiliated with MKBU and managed by Satsang Shiksha Parishad. The college site lists BCA, B.Sc. Information Technology and M.Sc. Information Technology, with course duration and published intake on its programme page. It also publishes activity, syllabus, result and academic-calendar pages. Confirm current admissions, fees and course availability with the college.", "Sardarnagar", "Gurukul Campus, Sardarnagar, Bhavnagar, Gujarat 364002", "0278-2568222", "https://swamigurukul.com/about.php", "https://swamigurukul.com/about.php"),
        ("L.R. Valia Arts and P.R. Mehta Commerce College", "Arts and commerce college", "MKBU-affiliated undergraduate college in Vidyanagar, managed by Bhavnagar Kelvani Mandal. It offers three-year B.A. across eight subject departments and B.Com. The college lists NSS, NCC, library, seminars and student activities. Apply through GCAS when admissions are open; confirm current subject combinations and fees.", "Vidyanagar", "Vidyanagar, Bhavnagar, Gujarat 364002", "Not provided", "https://vamcc.in/", "https://vamcc.in/"),
        ("M. J. College of Commerce", "Commerce and computer applications college", "A constituent college of MKBU in Vidyanagar, established in 1949. Its official pages list B.Com., BCA and M.Com. The college describes classrooms, computer lab, library, ICT-enabled learning, seminar halls, auditorium, NSS and NCC. Admissions follow current university and GCAS rules; verify live programmes, fees and seats with the college.", "Vidyanagar", "Near Jain Temple, Vidyanagar, Bhavnagar, Gujarat 364002", "0278-2510241", "https://www.mjcollege.co.in/", "https://www.mjcollege.co.in/"),
        ("Smt. N.C. Gandhi & Smt. B.V. Gandhi Mahila Arts & Commerce College", "Women's arts and commerce college", "Women's college at Diamond Chowk, Bhavnagar, affiliated with MKBU. Its official site lists B.A. and B.Com. and describes a library, computer lab, smart classrooms, Wi-Fi, placement cell, NCC, NSS, sports and CCTV-covered campus. The college also provides a girls' hostel through its managing trust; confirm admission, hostel availability and charges directly.", "Diamond Chowk", "883, Diamond Chowk, Bhavnagar, Gujarat 364001", "0278-2203180 / 2210108", "https://gandhimahilacollege.org.in/", "https://gandhimahilacollege.org.in/about/")
    ]
    for name, kind, description, area, address, phone, website, source in seed_colleges:
        if not db.execute("SELECT 1 FROM colleges WHERE name=?", (name,)).fetchone():
            db.execute("INSERT INTO colleges(name,type,description,area,address,phone,website,suitability,source,updated_at) VALUES(?,?,?,?,?,?,?,'Not specified',?,?)", (name,kind,description,area,address,phone,website,source,date.today().isoformat()))

    # Photos are embedded from each institution's own public website. Keep image
    # provenance with the record and leave the field blank where no reliable photo
    # file could be identified.
    college_photos = {
        "Maharaja Krishnakumarsinhji Bhavnagar University": (
            "https://www.mkbhavuni.edu.in/mkbhavuniweb/images/web-gallery/mkbu-uni.jpeg",
            "https://www.mkbhavuni.edu.in/mkbhavuniweb/"),
        "Government Medical College, Bhavnagar": (
            "https://www.gmcbhavnagar.edu.in/images/home_page_image.jpg",
            "https://www.gmcbhavnagar.edu.in/"),
        "Shantilal Shah Engineering College": (
            "https://ssgec.ac.in/assets/img/Home/Slider/Campus.png",
            "https://ssgec.ac.in/"),
        "Gyanmanjari Innovative University": (
            "https://gmiu.edu.in/gmiu/website_assets/images/360_virtual_tour-img/cc1.webp\nhttps://gmiu.edu.in/gmiu/website_assets/images/360_virtual_tour-img/cc2.webp",
            "https://gmiu.edu.in/"),
        "Sir P.P. Institute of Science": (
            "https://sirppscience.edu.in/college_new/images/main-slider/slide1.jpg",
            "https://sirppscience.edu.in/college_new/"),
        "Parekh Colleges, Mahuva": (
            "https://www.sbpedutrust.org/assets/images/gallery-home-infrastructure.png",
            "https://www.sbpedutrust.org/"),
        "Shree Swaminarayan College of Computer Science": (
            "https://swamigurukul.com/images/A19.jpg",
            "https://swamigurukul.com/about.php"),
        "L.R. Valia Arts and P.R. Mehta Commerce College": (
            "https://vamcc.in/assets/campus-hero.jpg",
            "https://vamcc.in/"),
        "Smt. N.C. Gandhi & Smt. B.V. Gandhi Mahila Arts & Commerce College": (
            "https://gandhimahilacollege.org.in/img/about.jpg",
            "https://gandhimahilacollege.org.in/about/"),
    }
    for college_name, (image_url, image_source) in college_photos.items():
        db.execute("UPDATE colleges SET image_url=?, image_source=? WHERE name=? AND (image_url IS NULL OR image_url='')",
                   (image_url, image_source, college_name))

    colleges_by_name = {r["name"]: r["id"] for r in db.execute("SELECT id,name FROM colleges")}
    course_seed = {
        "Government Engineering College, Bhavnagar": ["B.E. Civil Engineering", "B.E. Mechanical Engineering", "B.E. Electronics and Communication Engineering", "B.E. Computer Engineering", "B.E. Information Technology", "B.E. Information and Communication Technology", "M.E. Electronics and Communication Engineering"],
        "Shantilal Shah Engineering College": ["B.E. Civil Engineering", "B.E. Mechanical Engineering", "B.E. Information Technology", "B.E. Electrical Engineering", "M.E. Civil Engineering", "M.E. Electrical Engineering", "M.E. Electronics and Communication Engineering", "M.E. Information Technology", "PDDC Civil Engineering", "PDDC Mechanical Engineering"],
        "Government Medical College, Bhavnagar": ["MBBS", "Postgraduate medical programmes", "MLT / X-Ray Technician certificate courses"],
        "Samaldas Arts College": ["B.A. Home Science", "B.A. Sociology", "B.A. Gujarati", "B.A. Political Science", "B.A. Philosophy", "B.A. Economics", "B.A. Psychology", "B.A. English"],
        "Sir P.P. Institute of Science": ["B.Sc. Chemistry", "B.Sc. Physics", "B.Sc. Mathematics", "B.Sc. Botany", "B.Sc. Statistics", "B.Sc. Zoology", "B.Sc. Industrial Chemistry", "M.Sc. Industrial Chemistry"],
        "Gyanmanjari Innovative University": ["Engineering and Technology", "Science", "Pharmacy", "Commerce and Management", "Arts", "Computer Applications", "Law", "Design"],
        "Shree Swaminarayan College of Computer Science": ["Bachelor of Computer Applications (BCA)", "B.Sc. Information Technology", "M.Sc. Information Technology"],
        "L.R. Valia Arts and P.R. Mehta Commerce College": ["B.A. (Arts)", "B.Com. (Commerce)"],
        "M. J. College of Commerce": ["B.Com. (Commerce)", "BCA (Computer Applications)", "M.Com. (Commerce)"],
        "Smt. N.C. Gandhi & Smt. B.V. Gandhi Mahila Arts & Commerce College": ["B.A. (Arts)", "B.Com. (Commerce)"]
    }
    course_sources = {
        "Government Engineering College, Bhavnagar":"https://gecbhavnagar.ac.in/aboutcollege/aboutcollege",
        "Shantilal Shah Engineering College":"https://www.ssgec.ac.in/Courses.php",
        "Government Medical College, Bhavnagar":"https://www.gmcbhavnagar.edu.in/academic-course.php",
        "Samaldas Arts College":"https://samaldasartscollege.org/Courses.aspx",
        "Sir P.P. Institute of Science":"https://sirppscience.edu.in/college_new/",
        "Gyanmanjari Innovative University":"https://admission.gmiu.edu.in/courses-offered",
        "Shree Swaminarayan College of Computer Science":"https://swamigurukul.com/about.php",
        "L.R. Valia Arts and P.R. Mehta Commerce College":"https://vamcc.in/",
        "M. J. College of Commerce":"https://www.mjcollege.co.in/",
        "Smt. N.C. Gandhi & Smt. B.V. Gandhi Mahila Arts & Commerce College":"https://gandhimahilacollege.org.in/"
    }
    for college_name, course_names in course_seed.items():
        college_id = colleges_by_name.get(college_name)
        if college_id:
            for course_name in course_names:
                if not db.execute("SELECT 1 FROM courses WHERE college_id=? AND name=?", (college_id,course_name)).fetchone():
                    db.execute("INSERT INTO courses(college_id,name,eligibility,fee,fee_period,academic_year) VALUES(?,?,?,'Not provided','Not provided','Check current year')", (college_id,course_name,"Check current eligibility and admission requirements on the official course page: "+course_sources[college_name]))

    # Add course facts only when the institution publishes them. Seat counts and
    # fees are snapshots of the linked sources and must be checked for each intake.
    course_updates = {
        "Government Medical College, Bhavnagar": {
            "MBBS": ("4.5 years academic study + 12-month compulsory rotating internship under NMC regulations", "200 undergraduate seats listed by the college", "https://www.gmcbhavnagar.edu.in/"),
            "Postgraduate medical programmes": ("Course duration varies by medical specialty", "132 postgraduate seats across 20 disciplines listed by the college", "https://www.gmcbhavnagar.edu.in/"),
            "MLT / X-Ray Technician certificate courses": ("Certificate course duration varies; check current notice", "Not published", "https://www.gmcbhavnagar.edu.in/downloads.php"),
        },
        "Shantilal Shah Engineering College": {
            "B.E. Civil Engineering": ("4 years (standard full-time B.E.; confirm current admission notice)", "120 seats listed", "https://www.ssgec.ac.in/Courses.php"),
            "B.E. Mechanical Engineering": ("4 years (standard full-time B.E.; confirm current admission notice)", "90 seats listed", "https://www.ssgec.ac.in/Courses.php"),
            "B.E. Information Technology": ("4 years (standard full-time B.E.; confirm current admission notice)", "120 seats listed", "https://www.ssgec.ac.in/Courses.php"),
            "B.E. Electrical Engineering": ("4 years (standard full-time B.E.; confirm current admission notice)", "60 seats listed", "https://www.ssgec.ac.in/Courses.php"),
            "M.E. Civil Engineering": ("2 years (standard full-time M.E.; confirm current admission notice)", "18 seats listed", "https://www.ssgec.ac.in/Courses.php"),
            "M.E. Electrical Engineering": ("2 years (standard full-time M.E.; confirm current admission notice)", "18 seats listed", "https://www.ssgec.ac.in/Courses.php"),
            "M.E. Electronics and Communication Engineering": ("2 years (standard full-time M.E.; confirm current admission notice)", "18 seats listed", "https://www.ssgec.ac.in/Courses.php"),
            "M.E. Information Technology": ("2 years (standard full-time M.E.; confirm current admission notice)", "18 seats listed", "https://www.ssgec.ac.in/Courses.php"),
            "PDDC Civil Engineering": ("Part-time; ask the college about the current duration", "20 seats listed", "https://www.ssgec.ac.in/Courses.php"),
            "PDDC Mechanical Engineering": ("Part-time; ask the college about the current duration", "20 seats listed", "https://www.ssgec.ac.in/Courses.php"),
        },
        "Sir P.P. Institute of Science": {
            "B.Sc. Botany": ("3 years", "Not published", "https://sirppscience.edu.in/courses.php"),
            "B.Sc. Statistics": ("3 years", "Not published", "https://sirppscience.edu.in/courses.php"),
            "B.Sc. Zoology": ("3 years", "Not published", "https://sirppscience.edu.in/courses.php"),
            "B.Sc. Microbiology": ("3 years; check current subject combinations", "Not published", "https://sirppscience.edu.in/courses.php"),
            "B.Sc. Industrial Chemistry": ("3 years", "Not published", "https://sirppscience.edu.in/courses.php"),
            "B.Sc. Chemistry": ("3 years", "Not published", "https://sirppscience.edu.in/courses.php"),
            "B.Sc. Physics": ("3 years", "Not published", "https://sirppscience.edu.in/courses.php"),
            "B.Sc. Mathematics": ("3 years", "Not published", "https://sirppscience.edu.in/courses.php"),
            "M.Sc. Industrial Chemistry": ("2 years / 4 semesters", "Not published", "https://sirppscience.edu.in/courses.php"),
        },
        "Shree Swaminarayan College of Computer Science": {
            "Bachelor of Computer Applications (BCA)": ("3 years / 6 semesters (as published by the college)", "330 seats published by the college", "https://swamigurukul.com/about.php"),
            "B.Sc. Information Technology": ("3 years / 6 semesters (as published by the college)", "66 seats published by the college", "https://swamigurukul.com/about.php"),
            "M.Sc. Information Technology": ("2 years (as published by the college)", "60 seats published by the college", "https://swamigurukul.com/about.php"),
        },
        "L.R. Valia Arts and P.R. Mehta Commerce College": {
            "B.A. (Arts)": ("3 years / 6 semesters (as published by the college)", "Not published", "https://vamcc.in/"),
            "B.Com. (Commerce)": ("3 years / 6 semesters (as published by the college)", "Not published", "https://vamcc.in/"),
        },
        "Smt. N.C. Gandhi & Smt. B.V. Gandhi Mahila Arts & Commerce College": {
            "B.A. (Arts)": ("3 years (as published by the college; confirm current structure)", "Not published", "https://gandhimahilacollege.org.in/courses-b-a/"),
            "B.Com. (Commerce)": ("3 years (as published by the college; confirm current structure)", "Not published", "https://gandhimahilacollege.org.in/courses-b-com/"),
        },
    }
    for college_name, updates in course_updates.items():
        college_id = colleges_by_name.get(college_name)
        if college_id:
            for course_name, (duration, intake, source_url) in updates.items():
                db.execute("UPDATE courses SET duration=?,intake=?,course_source=? WHERE college_id=? AND name=?",
                           (duration, intake, source_url, college_id, course_name))
    # Separate the medical course pathways so a certificate applicant is not
    # shown the NEET route intended for MBBS / postgraduate medical admission.
    gmc_id = colleges_by_name.get("Government Medical College, Bhavnagar")
    if gmc_id:
        db.execute("UPDATE courses SET eligibility=?,course_source=? WHERE college_id=? AND name='MBBS'",
                   ("Admission uses NEET-UG and the current official counselling process. See the college prospectus and current counselling notice for eligibility and seat category.", "https://www.gmcbhavnagar.edu.in/", gmc_id))
        db.execute("UPDATE courses SET eligibility=?,course_source=? WHERE college_id=? AND name='Postgraduate medical programmes'",
                   ("Admission uses the applicable NEET-PG counselling process. Specialty-wise entry requirements and seats are in the current prospectus and counselling notice.", "https://www.gmcbhavnagar.edu.in/", gmc_id))
        db.execute("UPDATE courses SET eligibility=?,course_source=? WHERE college_id=? AND name='MLT / X-Ray Technician certificate courses'",
                   ("Check the current college certificate-course notice for qualifying education, selection process and application dates.", "https://www.gmcbhavnagar.edu.in/downloads.php", gmc_id))
    # The university currently publishes a very large, changing catalogue. These
    # example programmes are displayed with their published duration/intake; the
    # full live catalogue remains the source of truth for other specialisations.
    gmiu_id = colleges_by_name.get("Gyanmanjari Innovative University")
    if gmiu_id:
        gmiu_examples = [
            ("B.Tech Computer Engineering — example programme", "4 years", "180 seats listed"),
            ("B.Tech Information Technology — example programme", "4 years", "120 seats listed"),
            ("B.Sc. Chemistry — example programme", "4 years", "60 seats listed"),
            ("BCA — example programme", "4 years", "120 seats listed"),
            ("B.Com. Honours in Banking and Insurance — example programme", "4 years", "60 seats listed"),
            ("BBA Honours in Financial Management — example programme", "4 years", "60 seats listed"),
        ]
        for name, duration, intake in gmiu_examples:
            if not db.execute("SELECT 1 FROM courses WHERE college_id=? AND name=?", (gmiu_id, name)).fetchone():
                db.execute("INSERT INTO courses(college_id,name,eligibility,fee,fee_period,academic_year,duration,intake,course_source) VALUES(?,?,?,'Check current fee schedule','Check current fee schedule','2026-27',?,?,?)",
                           (gmiu_id, name, "Check the live admission page for this programme's current eligibility and entry route.", duration, intake, "https://admission.gmiu.edu.in/courses-offered"))

    # The Parekh group publishes current program duration, basic entry criteria,
    # and annual fee schedules across its eight constituent colleges.
    parekh_id = colleges_by_name.get("Parekh Colleges, Mahuva")
    if parekh_id:
        parekh_programs = [
            ("BCA — Smt. K. B. Parekh College of Computer Science", "3 years", "10+2", "180 seats listed", "₹28,200", "2026-27 annual tuition"),
            ("MCA — Smt. K. B. Parekh College of Computer Science", "2 years", "Graduate-level eligibility as per university norms", "Not published", "₹50,000", "2026-27 annual tuition"),
            ("MBA — Smt. K. B. Parekh College of Computer Science", "2 years", "Graduate-level eligibility as per university norms", "Not published", "₹50,000", "2026-27 annual tuition"),
            ("BBA — Shree H. K. Parekh College of Management", "3 years", "10+2 from a recognized board", "Not published", "₹20,000", "2026-27 annual tuition"),
            ("B.A. — Shree Parekh Science, Arts and Commerce College", "3 years", "10+2", "Not published", "₹2,375", "2026-27 annual tuition"),
            ("B.Com. — Shree Parekh Science, Arts and Commerce College", "3 years", "10+2", "Not published", "₹2,375", "2026-27 annual tuition"),
            ("B.Sc. — Shree Parekh Science, Arts and Commerce College", "3 years", "10+2 Science", "Not published", "₹1,975", "2026-27 annual tuition"),
            ("B.A. — Shree Parekh Arts College (Self-Finance)", "3 years", "10+2", "Not published", "₹11,700", "2026-27 annual tuition"),
            ("B.Com. — Shree Parekh Commerce College (Self-Finance)", "3 years", "10+2", "Not published", "₹11,700", "2026-27 annual tuition"),
            ("B.Sc. — Shree Parekh Science College (Self-Finance)", "3 years", "10+2 Science", "Not published", "₹29,200", "2026-27 annual tuition"),
            ("M.Com. — Shree Parekh Science, Arts and Commerce College", "2 years", "Graduation in commerce or equivalent as per university norms", "Not published", "₹14,980", "2026-27 annual tuition"),
            ("LL.B. — Shree Parekh Law College (Self-Finance)", "3 years", "After graduation, as per university norms", "Not published", "₹16,000", "2026-27 annual tuition"),
            ("Diploma in Fashion Designing — Shree Parekh Arts College (Self-Finance)", "2 years", "10+", "Not published", "₹21,250", "2026-27 annual tuition"),
            ("PGDMLT — Shree Parekh Science College (Self-Finance)", "1 year", "Science-background eligibility as per current academic rules", "60 seats listed", "₹51,250", "2026-27 annual tuition"),
            ("B.E. Information Technology — Shree Parekh Engineering College", "4 years", "10+2 Science / diploma route as per engineering admission rules", "Not published", "₹55,000", "2026-27 annual tuition"),
            ("B.E. Computer Engineering — Shree Parekh Engineering College", "4 years", "10+2 Science / diploma route as per engineering admission rules", "Not published", "₹55,000", "2026-27 annual tuition"),
            ("B.E. Food Technology — Shree Parekh Engineering College", "4 years", "10+2 Science / diploma route as per engineering admission rules", "Not published", "₹55,000", "2026-27 annual tuition"),
            ("B.Voc. — Shree Parekh Engineering College", "4 years", "10+2", "Not published", "₹33,000", "2026-27 annual tuition"),
        ]
        parekh_source = "https://sbpedutrust.org/programs/"
        for name, duration, eligibility, intake, fee, fee_period in parekh_programs:
            if not db.execute("SELECT 1 FROM courses WHERE college_id=? AND name=?", (parekh_id, name)).fetchone():
                db.execute("INSERT INTO courses(college_id,name,eligibility,fee,fee_period,academic_year,duration,intake,course_source) VALUES(?,?,?,?,?,'2026-27',?,?,?)",
                           (parekh_id, name, eligibility, fee, fee_period, duration, intake, parekh_source))

    extra_hostels = [
        ("Government Engineering College hostels", "Vidyanagar", "Government Engineering College, Vidyanagar, Bhavnagar", "Not provided", "Boys and girls (college notices list separate hostel admission)", "Not provided", "Not provided", "Not provided", "Not provided", "Not confirmed", "College hostel notices and admission information. Contact the college for current vacancies, eligibility and fees.", "https://gecbhavnagar.ac.in/firstyearstudents/firstyearstudents"),
        ("Shantilal Shah Engineering College boys hostel", "Sidsar", "New Sidsar Campus, Post Vartej, Bhavnagar 364060", "+91 63519 63332", "Boys", "Not provided", "Not provided", "Not provided", "College brochure describes a student-managed mess; confirm current food and charges", "Not provided", "The college publishes hostel notices and admission information. Vacancies and fees change; check with the college.", "https://ssgec.ac.in/Hostel.php"),
        ("Sir P.P. Institute of Science hostels", "Mahatma Gandhi Campus", "Gijubhai Badheka Marg, Mahatma Gandhi Campus, Bhavnagar", "0278-2563952", "Boys and girls (separate accommodation listed)", "Not provided", "Not provided", "Capacity listed on Gujarat Common Admission Services; room details not provided", "Not provided", "Not confirmed", "Admissions listing reports boys' and girls' hostel facilities. Confirm current eligibility, fees and vacancies with the institute.", "https://gcas.gujgov.edu.in/CMSFORMS/EBrochureDetails.aspx?collegeId=U5nWyUwjy31me71VQD7g8Q%3D%3D")
        ,("Government girls hostel, Mahuva", "Mahuva", "Behind Taluka Seva Sadan, road between Taluka Seva Sadan and Mamlatdar Office, bypass road, Mahuva", "Not provided", "Girls", "Not provided", "Not provided", "Not provided", "Not provided", "Not confirmed", "Government directory listing. Confirm eligibility, admission dates and current availability with the department.", "https://sje.gujarat.gov.in/ddcw/Government-Hostels?lang=English"),
        ("Baxipanch girls hostel, Manar", "Manar, Talaja", "At Manar, Taluka Talaja, Bhavnagar district", "Not provided", "Girls", "Not provided", "Not provided", "Not provided", "Not provided", "Not confirmed", "Grant-in-aid hostel listing. Confirm eligibility, admission and vacancies directly.", "https://sje.gujarat.gov.in/ddcw/chatralayo-Bhavnagar?lang=English"),
        ("Baxipanch boys hostel, Manar", "Manar, Talaja", "At Manar, Taluka Talaja, Bhavnagar district", "Not provided", "Boys", "Not provided", "Not provided", "Not provided", "Not provided", "Not confirmed", "Grant-in-aid hostel listing. Confirm eligibility, admission and vacancies directly.", "https://sje.gujarat.gov.in/ddcw/chatralayo-Bhavnagar?lang=English")
    ]
    for name, area, address, phone, suitability, rent, deposit, rooms, food, availability, notes, source in extra_hostels:
        if not db.execute("SELECT 1 FROM hostels WHERE name=?", (name,)).fetchone():
            db.execute("INSERT INTO hostels(name,area,address,phone,suitability,rent,deposit,rooms,food,laundry,availability,notes,source,updated_at) VALUES(?,?,?,?,?,?,?, ?,?,'Not provided',?,?,?,?)", (name,area,address,phone,suitability,rent,deposit,rooms,food,availability,notes,source,date.today().isoformat()))

    resources_seed = [
        ("SWAYAM — Government online courses", "Online courses", "All streams", "Self-paced / scheduled", "https://swayam.gov.in/"),
        ("ePathshala — NCERT learning resources", "School and foundational learning", "School", "Not provided", "https://epathshala.nic.in/"),
        ("Gujarat Common Admission Services", "Admissions and college information", "Higher education in Gujarat", "Admission portal", "https://gcas.gujgov.edu.in/"),
        ("National Scholarship Portal", "Scholarship applications and notices", "Check each scheme", "Current application window varies by scheme", "https://scholarships.gov.in/All-Scholarships"),
        ("ACPC Gujarat admissions", "Professional course admissions", "Engineering, pharmacy, management and other professional courses", "Current notices and counselling schedules", "https://gujacpc.admissions.nic.in/"),
        ("Digital Gujarat services", "Gujarat government student services", "Scholarships and citizen services", "Use the current portal notices", "https://www.digitalgujarat.gov.in/"),
        ("UGC e-PG Pathshala", "Free postgraduate learning material", "University and postgraduate subjects", "Online learning resources", "https://epgp.inflibnet.ac.in/"),
        ("National Digital Library of India", "Books and study material", "School, college and research learners", "Searchable digital collection", "https://ndl.iitkgp.ac.in/"),
        ("DigiLocker", "Digital academic documents", "Students and graduates", "Check supported documents and issuer details", "https://www.digilocker.gov.in/")
    ]
    for title, subject, course, semester, resource_url in resources_seed:
        if not db.execute("SELECT 1 FROM resources WHERE title=?", (title,)).fetchone():
            db.execute("INSERT INTO resources(title,subject,course,semester,url,rights_confirmed,status) VALUES(?,?,?,?,?,1,'approved')",(title,subject,course,semester,resource_url))
    resource_details = {
        "SWAYAM — Government online courses": "Free online courses from school level through university study. Learners can watch lessons, use course materials and take assessments; certificates may require a paid proctored exam. Check each course page for its schedule and certificate rules.",
        "ePathshala — NCERT learning resources": "NCERT digital textbooks and learning resources for school learners, teachers and parents. Browse or download items through the official portal or app; available material depends on the class and subject.",
        "Gujarat Common Admission Services": "Gujarat's common application portal for participating colleges. Use it to check the current participating-college list, programme choices, application steps and published notices; not every institution necessarily uses GCAS.",
        "National Scholarship Portal": "Government of India's portal for listed central and participating state scholarship schemes. Search by scheme and read its own eligibility, documents, dates and renewal rules before applying.",
        "ACPC Gujarat admissions": "The state admission committee publishes notices and counselling information for professional programmes such as engineering and pharmacy. Choose the relevant course section and current admission year; eligibility and dates vary by programme.",
        "Digital Gujarat services": "Gujarat government online services include student scholarship applications and other citizen services. Sign in only through the official portal and follow the checklist shown for the selected scheme.",
        "UGC e-PG Pathshala": "Free postgraduate e-content arranged by subject and module. Use it as study material alongside your university syllabus; it is not an admission or degree-awarding portal.",
        "National Digital Library of India": "A searchable collection of learning materials for school, college and research learners. Some materials may require login or follow separate access and copyright rules shown by the source.",
        "DigiLocker": "Government digital document wallet for documents issued by participating boards, universities and agencies. Check the issuer and document type in DigiLocker; uploading a file yourself is different from a verified issued document."
    }
    for title, details in resource_details.items():
        db.execute("UPDATE resources SET details=? WHERE title=?", (details, title))
    db.execute("DELETE FROM resources WHERE title='Gujarat University student learning resources'")

    local_seed = [
        ("Barton Library", "Library", "Diwanpara Road", "Barton Library, Diwanpara Road, Bhavnagar 364001", "+91 278-2428438", "https://bartonlibrarybhavnagar.org/"),
        ("GSRTC Bhavnagar Bus Station enquiry", "Transport information", "Bhavnagar", "Bhavnagar Bus Station", "0278-2424147", "https://www.gsrtc.in/site/downloads/innerPages/busEnquiry.html"),
        ("Bhavnagar District Student Corner", "Student scholarships and Jan Seva Kendra", "Bhavnagar", "Taluka Seva Sadan, Bhavnagar 364001", "Not provided", "https://bhavnagar.nic.in/service/student-corner/"),
        ("Developing Castes Welfare District Office", "Scholarship and hostel guidance", "Bhavnagar", "District Seva Sadan-2, G-6, Annexy Building, Bhavnagar", "0278-2422696", "https://sje.gujarat.gov.in/ddcw/information/1452?lang=english"),
        ("Scheduled Caste Welfare District Office", "Scholarship guidance", "Bhavnagar", "M.S. Building, Annex Building, Bhavnagar", "0278-2515729", "https://sje.gujarat.gov.in/dscw/Contactus?lang=English"),
        ("Bhavnagar Collector Office", "District public services", "Bhavnagar", "Jilla Seva Sadan, Bhavnagar 364001", "Not provided", "https://bhavnagar.nic.in/contact-us/")
    ]
    for name, category, area, address, phone, source in local_seed:
        if not db.execute("SELECT 1 FROM facilities WHERE name=?", (name,)).fetchone():
            db.execute("INSERT INTO facilities(name,category,area,address,phone,source,status) VALUES(?,?,?,?,?,?,'approved')",(name,category,area,address,phone,source))
    facility_details = {
        "Barton Library": "Public library in Bhavnagar. Its website provides information for visitors; confirm membership requirements, opening hours and reading-room access before visiting.",
        "GSRTC Bhavnagar Bus Station enquiry": "Use this official enquiry number to ask GSRTC about intercity buses, boarding points and current service. The directory does not provide a live bus location.",
        "Bhavnagar District Student Corner": "District student service page links scholarship information and Jan Seva Kendra services. Follow the linked scheme or service page for the current application process.",
        "Developing Castes Welfare District Office": "District contact listed by Gujarat's Developing Castes Welfare department. Call to ask which office handles your category and scheme; bring the current portal checklist when seeking application help.",
        "Scheduled Caste Welfare District Office": "District contact listed by Gujarat's Scheduled Caste Welfare department. Contact the office for scheme guidance and verify final eligibility and application status on the official portal.",
        "Bhavnagar Collector Office": "District administration contact page for public services. Use the official page to find the correct department and current contact details for your request."
    }
    for name, details in facility_details.items():
        db.execute("UPDATE facilities SET details=? WHERE name=?", (details, name))
    db.execute("UPDATE facilities SET category='Student scholarships and Jan Seva Kendra',address='Taluka Seva Sadan, Bhavnagar 364001',source='https://bhavnagar.nic.in/service/student-corner/' WHERE name='Bhavnagar District Student Corner'")
    db.execute("UPDATE resources SET semester='Current application window varies by scheme' WHERE title='National Scholarship Portal'")

    if not db.execute("SELECT 1 FROM transport WHERE provider='GSRTC Bhavnagar Bus Station enquiry' LIMIT 1").fetchone():
        db.execute("INSERT INTO transport(provider,origin,destination,mode,stops,days,timings,fare,availability,contact,source,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",("GSRTC Bhavnagar Bus Station enquiry","Bhavnagar","Ask operator for your destination","State bus enquiry","Not provided","Not provided","Not provided","Not provided","Not confirmed","0278-2424147","https://www.gsrtc.in/site/downloads/innerPages/busEnquiry.html",date.today().isoformat()))

    # Official BMC route maps contain route and stop sequences, but not fares or service times.
    bmc_routes = [
        ("BMC City Bus — Route 1", "Gangajaliya Bus Stop", "Top 3 Bus Depot", "Bhavnagar Green Gati city bus", "Jashonath Circle → Bhidbhanjan Mahadev → Sant Kunvaram Chowk → Madhav Darshan → Sahakari Hat → Reliance Mart → Atabhai Chowk → Sardar Mandal → Nirmal Plaza → Bhangli Gate → Ram Mantra Temple → Dukhishyam Circle → Leela Circle → Shiv Raksh Complex → Top 3 Circle → D-Mart", "Check current days in the official app", "Check live timetable", "Check fare in the official app", "Check current availability", "0278-2424801", "https://www.bmcgujarat.com/media/rgtnc2gx/routes.pdf"),
        ("BMC City Bus — Route 4", "Gangajaliya Bus Stop", "Adhewada Gram Panchayat", "Bhavnagar Green Gati city bus", "Haluriya Chowk → Crescent Circle → Don Chowk → Mahila College Circle → Subhashnagar Jain Derasar → Bavo Flat → Rubber Society → Shivaji Circle → Amardeep Society → BMC East Zonal Office → Shreeji Party Plot → Vrundavan Garden → Top 3 Circle → Adhewada Gram Panchayat", "Check current days in the official app", "Check live timetable", "Check fare in the official app", "Check current availability", "0278-2424801", "https://www.bmcgujarat.com/media/rgtnc2gx/routes.pdf"),
        ("BMC City Bus — Route 6", "Gangajaliya Bus Stop", "Akawada Village", "Bhavnagar Green Gati city bus", "Jashonath Circle → Bhidbhanjan Mahadev → Sant Kunvaram Chowk → Madhav Darshan → Sahakari Hat → Reliance Mart → Sardar Mandal → Atabhai Chowk → Sardar Nagar Circle → Jodha Ana Circle → Shivaji Circle → Chaku Talavdi → Mangesh Complex → Fatima Convent School → Sahajanand School Dhodha Bypass → Akawada Village", "Check current days in the official app", "Check live timetable", "Check fare in the official app", "Check current availability", "0278-2424801", "https://www.bmcgujarat.com/media/rgtnc2gx/routes.pdf"),
        ("BMC City Bus — Route 8", "Gangajaliya Bus Stop", "Shantilal Shah Engineering College", "Bhavnagar Green Gati city bus", "Jashonath Circle → Bhidbhanjan Mahadev → Sant Kunvaram Chowk → Madhav Darshan → Sahakari Hat → Parimal Chowk → Central Salt Institute → Samaldas College → Valentine Circle → Aksharwadi → Dilbahar Water Tank → Gyanguru School → Pirani Circle → Bhagwati Circle → Kabir Ashram Road → Sardar Patel Institute → Hill Park Junction → Oaj Institute → Shantilal Shah College", "Check current days in the official app", "Check live timetable", "Check fare in the official app", "Check current availability", "0278-2424801", "https://www.bmcgujarat.com/media/rgtnc2gx/routes.pdf"),
        ("BMC City Bus — Route 12", "Gangajaliya Bus Stop", "Valukad Village", "Bhavnagar Green Gati city bus", "Jashonath Circle → Panwadi → S.T. Bus Stand → Nilambag Circle → University Gate (Jawahar Hospital) → Kalubhai Circle → Bor Talav New Park → Bor Talav Boating Point → ISKCON → Sardar Patel Institute → Hill Park Junction → Sihor Village → Shampara Junction → Valukad High School → Valukad Village", "Check current days in the official app", "Check live timetable", "Check fare in the official app", "Check current availability", "0278-2424801", "https://www.bmcgujarat.com/media/rgtnc2gx/routes.pdf"),
        ("BMC City Bus — Route 13", "Gangajaliya Bus Stop", "Nishkalank Mahadev via Ghogha", "Bhavnagar Green Gati city bus", "Haluriya Chowk → Crescent Circle → Meghani Circle → Shivaji Circle → Mokhaji Circle → Ghogha Circle → Fatima Convent School → Akawada Village → Ghogha Village → Nawa Ratanpar → Gundi Village → Koliyak Village → Nishkalank Mahadev", "Check current days in the official app", "Check live timetable", "Check fare in the official app", "Check current availability", "0278-2424801", "https://www.bmcgujarat.com/media/rgtnc2gx/routes.pdf")
    ]
    for route in bmc_routes:
        if not db.execute("SELECT 1 FROM transport WHERE provider=?", (route[0],)).fetchone():
            db.execute("INSERT INTO transport(provider,origin,destination,mode,stops,days,timings,fare,availability,contact,source,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (*route,date.today().isoformat()))

    gsrtc_points = [("Sihor", "0284-6222174"), ("Vallabhipur", "0284-1222465"), ("Umrala", "0284-3235135"), ("Mahuva", "0284-4222217"), ("Talaja", "0284-2222054"), ("Palitana", "0284-8252168")]
    for town, phone in gsrtc_points:
        provider=f"GSRTC {town} bus station / control point"
        if not db.execute("SELECT 1 FROM transport WHERE provider=?", (provider,)).fetchone():
            db.execute("INSERT INTO transport(provider,origin,destination,mode,stops,days,timings,fare,availability,contact,source,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (provider,"Bhavnagar district",town,"GSRTC bus service","Call the station to confirm route and boarding point","Check with GSRTC","Check with GSRTC","Check with GSRTC","Not confirmed",phone,"https://www.gsrtc.in/site/downloads/innerPages/busEnquiry.html",date.today().isoformat()))

    if not db.execute("SELECT 1 FROM deadlines WHERE title='National Scholarship Portal — 2026-27 schemes' LIMIT 1").fetchone():
        db.execute("INSERT INTO deadlines(title,provider,eligibility,opening_date,closing_date,official_url,documents,source,status) VALUES(?,?,?,?,?,?,?,?, 'approved')",("National Scholarship Portal — 2026-27 schemes","Government of India","Eligibility and application dates vary by scheme. Check the official portal before applying.","2026-06-01",None,"https://scholarships.gov.in/All-Scholarships","Check the selected scheme's official checklist.","https://scholarships.gov.in/All-Scholarships"))

    scholarships = [
        ("Mukhyamantri Yuva Swavalamban Yojana (MYSY)", "Education Department, Government of Gujarat", "For eligible Gujarat students entering degree, diploma or degree-after-diploma study. Official FAQ lists 80 percentile in Std. 12 for degree, 80 percentile in Std. 10 for diploma, or 65% in diploma for degree-after-diploma, and family income up to ₹6 lakh per year. Check the current portal for admission and renewal conditions.", "Tuition support is 50% of fee up to course limits in the official FAQ (for example, up to ₹2 lakh for medical/dental, ₹50,000 for specified professional courses, ₹25,000 diploma, and ₹10,000 for listed general degree courses). Eligible students may also receive prescribed lodging/food and one-time instrument/book support subject to current rules.", "https://mysy.guj.nic.in/", "https://mysy.guj.nic.in/Noticeboard/FAQs.pdf", "Aadhaar, qualifying exam marksheet, admission proof, fee receipts, bank details, income documents and any course/hostel proofs requested by the current checklist."),
        ("Hon. Chief Minister Scholarship Scheme (CMSS)", "Education Department, Government of Gujarat", "For students who meet one of seven notified special-category criteria. The official MYSY FAQ states family income must be ₹4.5 lakh per year or less and selection is merit based. The exact category, course and application conditions must be checked on the live CMSS portal.", "Amount and course coverage depend on the applicable category and current portal rules. Confirm the current award amount before applying.", "https://scholarships.gujarat.gov.in/", "https://mysy.guj.nic.in/Noticeboard/FAQs.pdf", "Category proof, income proof, marksheets, admission and fee documents, identity and bank details as listed on the live portal."),
        ("GOI Post Matric Scholarship for SC Students (Gujarat)", "Director, Scheduled Caste Welfare, Government of Gujarat", "For Scheduled Caste students pursuing eligible post-matric courses, subject to the Government of India scheme rules; Gujarat's scheme page lists a parental income ceiling of ₹2.5 lakh per year.", "Academic allowance depends on course group and hosteller/day-scholar status: the official scheme page lists ₹4,000–₹13,500 yearly for hostellers and ₹2,500–₹7,000 for day scholars, plus approved tuition and other fees where eligible.", "https://www.digitalgujarat.gov.in/", "https://sje.gujarat.gov.in/DSCW/schemes/1521?lang=English", "Caste and income certificates, previous marksheet, admission/course proof, fee details, bank account and documents requested by Digital Gujarat and the institution."),
        ("Bhagwan Budhdh Post-SSC Scholarship for SC Girls", "Director, Scheduled Caste Welfare, Government of Gujarat", "For Scheduled Caste girls in eligible post-SSC courses. The published scheme page lists an income condition above ₹2.5 lakh and qualifying marks/percentile requirements for diploma and graduate entry; verify the exact current rule on the scheme page.", "Group-wise academic allowance is listed at ₹4,000–₹13,500 yearly for hostellers and ₹2,500–₹7,000 for day scholars, plus approved tuition and other fees where eligible.", "https://www.digitalgujarat.gov.in/", "https://sje.gujarat.gov.in/Dscw/schemes/1519?lang=English", "Caste certificate, marksheets, admission proof, income documents, bank details and the current portal checklist."),
        ("Post-SSC Scholarship to SEBC Girls", "Director, Developing Castes Welfare, Government of Gujarat", "For eligible girls from Socially and Educationally Backward Classes continuing in post-SSC study. The published scheme page says there is no annual income limit; course group and other current rules still apply.", "The scheme page lists monthly support by course group and hosteller/day-scholar status. Check the official page for the amount applicable to the course and current academic year.", "https://www.digitalgujarat.gov.in/", "https://sje.gujarat.gov.in/ddcw/schemes/1478?lang=english", "SEBC and gender/category proof, marksheets, admission/course details, bank information and current portal checklist."),
        ("Post-SSC Scholarship for SEBC Students Living in Hostels", "Director, Developing Castes Welfare, Government of Gujarat", "For SEBC students in Std. 11, Std. 12, graduation or post-graduation who live in a hostel. The published scheme page lists an annual family income limit of ₹1.5 lakh; confirm current course and hostel conditions.", "Monthly assistance varies by course group and hosteller/day-scholar status. Check the official scheme page for current amounts and rules.", "https://www.digitalgujarat.gov.in/", "https://sje.gujarat.gov.in/ddcw/schemes/1486?lang=english", "SEBC certificate, income proof, hostel and admission proof, marksheets, bank details and current portal checklist."),
        ("Gujarat student scholarship applications — Digital Gujarat", "Government of Gujarat", "Digital Gujarat hosts multiple pre-matric and post-matric scholarship services, including category-based schemes. Eligibility, income limits and study level depend on the selected scheme; use the portal to find the one matching your category and course.", "Benefits differ by scheme and may include scholarship allowance, fee assistance or related student support. No single amount applies to every applicant.", "https://www.digitalgujarat.gov.in/", "https://dst.gujarat.gov.in/Home/ProjectsandInitiatives", "Use the selected scheme's portal checklist. Commonly requested records include identity, domicile/category and income proof, marksheets, admission/fee details and bank information.")
    ]
    for title, provider, eligibility, benefits, official_url, source, documents in scholarships:
        if not db.execute("SELECT 1 FROM deadlines WHERE title=?", (title,)).fetchone():
            db.execute("INSERT INTO deadlines(title,provider,eligibility,official_url,documents,source,verified_at,status,benefits) VALUES(?,?,?,?,?,?,?,'approved',?)", (title,provider,eligibility,official_url,documents,source,date.today().isoformat(),benefits))
    # The old starter record had a guessed NSP opening date. The portal does not
    # publish one universal date for every scheme, so remove that date if it is
    # still the seeded value and direct students to the live listing.
    db.execute("UPDATE deadlines SET opening_date=NULL,closing_date=NULL,verified_at=NULL WHERE title='National Scholarship Portal — 2026-27 schemes' AND opening_date='2026-06-01'")
    db.execute("UPDATE deadlines SET benefits=? WHERE title='Post-SSC Scholarship for SEBC Students Living in Hostels'", (
        "The official Gujarat scheme page lists monthly academic assistance by course group: Group A ₹750 hosteller / ₹350 day scholar; Group B ₹510 / ₹335; Group C ₹400 / ₹210; Group D ₹260 / ₹160. Its published annual family-income limit is ₹1.5 lakh. These are scheme-page figures; check the current application notice for changes and course-group mapping.",))
    db.execute("UPDATE deadlines SET benefits=? WHERE title='Post-SSC Scholarship to SEBC Girls'", (
        "The Gujarat scheme page lists monthly assistance by course group: Group A ₹280 hosteller / ₹125 day scholar; Group B ₹190 / ₹125; Group C ₹190 / ₹125; Group D ₹175 / ₹90; Group E ₹115 / ₹65. The page says there is no annual income limit. Confirm the current application notice and category rules.",))
    db.execute("UPDATE facilities SET address='Barton Library, Diwanpara Road, Bhavnagar 364001. Public site lists Tue-Sun hours; check its website for current timings.' WHERE name='Barton Library'")
    db.execute("UPDATE colleges SET description='Government engineering college at Sidsar. The official site lists B.E., M.E. and PDDC engineering programmes. Check directly for current admissions and fees.',area='Sidsar',address='New Sidsar Campus, Post Vartej, Sidsar, Bhavnagar 364060',phone='+91 63519 63332',website='https://www.ssgec.ac.in/Courses.php',source='https://www.ssgec.ac.in/Courses.php' WHERE name='Shantilal Shah Engineering College'")
    db.execute("UPDATE colleges SET address='Government Medical College, Opp. New Library, Gardi Gate, MKBU campus, Bhavnagar 364001',phone='0278-2511511',website='https://www.gmcbhavnagar.edu.in/',source='https://www.gmcbhavnagar.edu.in/' WHERE name='Government Medical College, Bhavnagar'")
    db.execute("UPDATE hostels SET notes='Official college hostel page publishes admission and fee notices. Check the latest notice or contact the college for vacancies, rules and charges.',phone='+91 63519 63332',source='https://ssgec.ac.in/Hostel.php' WHERE name='Shantilal Shah Engineering College boys hostel'")
    # Expand public-facing records with information published by the institutions.
    db.execute("UPDATE colleges SET description=?,source=?,website=?,phone='0278-2430002' WHERE name=?", (
        "Maharaja Krishnakumarsinhji Bhavnagar University (MKBU) is a public university on Gaurishanker Lake Road. Its official course list covers Arts, Science, Commerce, Management, Education, Law, Rural Studies and Homoeopathy, alongside university teaching departments and affiliated colleges. The university also lists a computer centre, library, auditorium, gym and student hostels. Use the current admission portal and department notices to check which courses are open and their entry rules.",
        "https://www.mkbhavuni.edu.in/mkbhavuniweb/courses.php", "https://www.mkbhavuni.edu.in/mkbhavuniweb/", "Maharaja Krishnakumarsinhji Bhavnagar University"))
    db.execute("UPDATE colleges SET description=? WHERE name=?", (
        "Government engineering college founded in 2004 and run by the Government of Gujarat. It is AICTE-recognised and affiliated with Gujarat Technological University (GTU). The official college profile lists B.E. programmes in Civil, Mechanical, Electronics and Communication, Computer, Information Technology, and Information and Communication Technology, plus an M.E. in Electronics and Communication. Hostel admissions are handled through separate boys’ and girls’ notices; check the current notice before applying.",
        "Government Engineering College, Bhavnagar"))
    db.execute("UPDATE colleges SET description=? WHERE name=?", (
        "A government medical college and teaching hospital in Bhavnagar. Its official site lists 200 undergraduate MBBS seats and 132 postgraduate seats across 20 disciplines, alongside MLT / X-Ray Technician certificate courses. The college publishes separate student and intern hostels, undergraduate mess arrangements, drinking water, hot water, recreation and security information. MBBS and postgraduate admissions use the current medical counselling process; check the college notice for certificate-course entry rules.",
        "Government Medical College, Bhavnagar"))
    db.execute("UPDATE colleges SET description=? WHERE name=?", (
        "A government engineering college at Sidsar in Bhavnagar district. Its official course page lists undergraduate, postgraduate and diploma-to-degree engineering programmes. The college publishes boys’ hostel admission and fee notices; current seats, charges and rules depend on each notice. Contact the college or hostel office before travelling or paying.",
        "Shantilal Shah Engineering College"))
    db.execute("UPDATE colleges SET description=? WHERE name=?", (
        "An arts college at Mahatma Gandhi Campus on Waghawadi Road. Its official site lists English, Hindi, Gujarati, Sanskrit, Economics, Sociology, Psychology, History, Political Science, Philosophy and Home Science. The college promotes humanities study, communication skills and student activities. Call during the published office hours to ask about current admission and subject combinations.",
        "Samaldas Arts College"))
    db.execute("UPDATE colleges SET description=?,area='Sidsar Road',address='Sidsar Road, Bhavnagar 364060',phone='+91 75749 49494',website='https://gmiu.edu.in/',source='https://gmiu.edu.in/gmiu/website/admission/transportation.php' WHERE name=?", (
        "A private university on Sidsar Road, Bhavnagar. Its published programme pages cover engineering and technology, pharmacy, science, management, computer applications, law, design, arts and other study areas. The university says it operates separate boys’ and girls’ hostels, student buses across Bhavnagar and nearby areas, and course-specific admissions. Ask the admissions desk for exact course, eligibility, fee and hostel details for the year you plan to join.",
        "Gyanmanjari Innovative University"))
    db.execute("UPDATE colleges SET description=?,website='https://sirppscience.edu.in/courses.php',source='https://sirppscience.edu.in/courses.php' WHERE name=?", (
        "A science college at Mahatma Gandhi Campus, affiliated with MKBU. Its official course information lists B.Sc. subjects including Chemistry, Physics, Mathematics, Botany, Zoology, Industrial Chemistry and Statistics, plus a two-year M.Sc. in Industrial Chemistry. The institute describes library, laboratories, internet, sports and separate boys’ and girls’ hostel facilities. Gujarat Common Admission Services lists hostel capacity, but current room availability and charges must be confirmed directly.",
        "Sir P.P. Institute of Science"))
    db.execute("UPDATE colleges SET description=?,source='https://sbpedutrust.org/programs/',website='https://sbpedutrust.org/' WHERE name=?", (
        "A group of eight constituent colleges at Mahuva in Bhavnagar district. Official programme listings include arts, commerce, science, computer applications, management, law and engineering. The group publishes course duration, broad entry eligibility and fees for the 2026–27 academic year; use the linked programme and fee pages to select the specific constituent college. Admissions help is available at the Mahuva campus.",
        "Parekh Colleges, Mahuva"))
    db.execute("UPDATE hostels SET rooms='Official layout lists separate blocks for undergraduate boys, undergraduate girls, interns, postgraduate students and nursing students. Room occupancy varies by block; check the layout.',food='Mess is listed for undergraduate hostels; postgraduate arrangements are separate. Confirm current meals and charges.',laundry='A washer-man service is listed on the hostel facilities page; confirm current service and charges.',availability='Not confirmed — contact the hostel office for current vacancies.',notes='The college publishes block-by-block hostel capacities, facilities, rules and admission forms. Layout capacity is not a current vacancy count. A published 2025–26 hostel-rule document lists a refundable ₹2,500 deposit; confirm current fees and rules before paying. The published rules say local students are not eligible; confirm this with the hostel office. Contact the hostel office for the current form and documents.',source='https://www.gmcbhavnagar.edu.in/hostel-facility.php',website='https://www.gmcbhavnagar.edu.in/hostel-layout.php',deposit='₹2,500 in published 2025–26 rules; verify current amount',phone='0278-2424500' WHERE name='Government Medical College hostels'")
    db.execute("UPDATE hostels SET rooms='Separate boys’ and girls’ hostel admission lists are published by the college; room occupancy not provided.',availability='Not confirmed — check the college’s latest hostel admission notice.',notes='The college publishes new-student hostel forms, separate boys’ and girls’ admission lists, and semester fee notices. The current notice board includes academic-year 2026–27 hostel updates. Eligibility, seat allotment, fees and deadlines vary by notice; download the latest form and contact the hostel in-charge.',source='https://gecbhavnagar.ac.in/firstyearstudents/firstyearstudents',website='https://gecbhavnagar.ac.in/firstyearstudents/firstyearstudents' WHERE name='Government Engineering College hostels'")
    db.execute("UPDATE hostels SET rooms='Boys’ hostel accommodation; room type and occupancy not provided on the current public hostel page.',availability='Not confirmed — check the latest admission notice.',notes='The college publishes hostel admission and semester-fee notices. The hostel page names the rector and block warden. Seat allotment, current fees, rules and food arrangements are subject to the latest notice; contact the hostel office before applying.',source='https://ssgec.ac.in/Hostel.php',website='https://ssgec.ac.in/Hostel.php' WHERE name='Shantilal Shah Engineering College boys hostel'")
    db.execute("UPDATE hostels SET rooms='Government Common Admission Services lists 144 boys’ hostel places and 81 girls’ hostel places; room sharing details are not published there.',availability='Not confirmed — contact the institute for current vacancies.',notes='Separate boys’ and girls’ hostels are listed by the Gujarat Common Admission Services profile. That profile also lists library, laboratories, sports, playground, auditorium and gymnasium. It reports hostel capacity of 144 boys and 81 girls; these are listed capacities, not a promise of current vacant beds. Contact the institute for admission rules, room details and charges.',source='https://gcas.gujgov.edu.in/CMSFORMS/EBrochureDetails.aspx?collegeId=U5nWyUwjy31me71VQD7g8Q%3D%3D',website='https://sirppscience.edu.in/' WHERE name='Sir P.P. Institute of Science hostels'")
    db.execute("UPDATE hostels SET phone='+91 75749 49494',website='https://gmiu.edu.in/gmiu/website/admission/transportation.php',rooms='The university says rooms accommodate about 5–6 students; confirm room sharing for your course and year.',food='The university admission FAQ mentions meals; confirm the current menu and charges.',laundry='University admission FAQ mentions laundry; confirm current availability and charges.',availability='Not confirmed — contact the hostel desk.',notes='The university describes separate boys’ and girls’ accommodation, study-friendly rooms and CCTV. It lists boys’ hostel near PM Awas / Hillpark Chokadi and girls’ hostel near Gyanmanjari School, Kaliyabid. Its admission FAQ also mentions security, Wi-Fi, laundry and meals. Ask the hostel desk for exact address, fees, rules and current room availability.',source='https://gmiu.edu.in/gmiu/website/admission/transportation.php' WHERE name='Gyanmanjari Innovative University hostels'")
    # Add the university hostel listing when the database was created before this detail was researched.
    if not db.execute("SELECT 1 FROM hostels WHERE name='Gyanmanjari Innovative University hostels'").fetchone():
        db.execute("INSERT INTO hostels(name,area,address,phone,website,suitability,rent,deposit,rooms,food,laundry,availability,notes,source,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            "Gyanmanjari Innovative University hostels", "Sidsar Road / Kaliyabid", "Separate boys’ and girls’ hostel locations in Bhavnagar; ask the university for directions", "+91 75749 49494", "https://gmiu.edu.in/gmiu/website/admission/transportation.php", "University students; separate boys’ and girls’ accommodation", "Not provided", "Not provided", "About 5–6 students per room as described by the university", "Meals mentioned by university; current plan and cost not provided", "Laundry mentioned by university; current cost not provided", "Not confirmed", "The university describes separate boys’ and girls’ accommodation, study-friendly rooms and CCTV. Boys’ hostel is listed near PM Awas / Hillpark Chokadi and girls’ hostel near Gyanmanjari School, Kaliyabid. The admission FAQ also mentions security, Wi-Fi, laundry and meals. Ask for exact address, fees, rules and current availability.", "https://gmiu.edu.in/gmiu/website/admission/transportation.php", date.today().isoformat()))
    if not db.execute("SELECT 1 FROM hostels WHERE name='MKBU University student hostels'").fetchone():
        db.execute("INSERT INTO hostels(name,area,address,phone,website,suitability,rent,deposit,rooms,food,laundry,availability,notes,source,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            "MKBU University student hostels", "Gaurishanker Lake Road", "University campus, Gaurishanker Lake Road, Bhavnagar 364001", "+91 278 2430002", "https://www.mkbhavuni.edu.in/mkbhavuniweb/hostel_facility.php", "University students; separate UG Arts, Science and Commerce hostel application forms are listed", "Not provided", "Not provided", "Not provided in the public hostel listing", "Not provided", "Not provided", "Not confirmed", "MKBU publishes separate admission forms for postgraduate, undergraduate Arts, Science and Commerce hostels. The public page does not show current room charges, facilities, capacity or vacancies. Ask the university hostel office for current admission dates, eligibility, documents, room arrangements and costs.", "https://www.mkbhavuni.edu.in/mkbhavuniweb/hostel_facility.php", date.today().isoformat()))
    hostel_enrichment = {
        "Government Medical College hostels": {
            "rooms": "The published layout lists separate blocks for undergraduate boys and girls, interns, postgraduate students and nursing students. It gives capacities by block; capacity is not the same as a current vacancy.",
            "facilities": "Published layout capacities include 204 places in the new undergraduate boys’ hostel, 240 in UG girls’ D Quarter, 64 in UG girls’ E Quarter, 102 for interns and separate PG / nursing accommodation.\nThe college’s Maharshi Charak Boys Hostel page describes a separate 50-room, 100-seat building; its rooms have two beds, tables, chairs, fans, lights and built-in cupboards.\nThe college lists UG mess/dining, RO drinking water, hot water, playground, indoor and outdoor recreation, laundry collection, cleaning and round-the-clock security. Confirm which facilities apply to your allotted hostel.",
            "admission": "Hostel application forms are published by the college; submit the current form and required documents during the stated admission/orientation process.\nRoom allotment is handled by authorised hostel staff.\nA ₹2,500 refundable deposit appears in the published 2025–26 rules; check the current fee notice before paying.",
            "rules": "The published hostel rules say local students are not eligible for college hostel accommodation; confirm the current rule with the hostel office.\nUse the room allotted to you and get permission before changing rooms or staying away for a long period.\nFollow the current hostel rules and anti-ragging policy; ask the warden if anything is unclear.",
            "image_url": "https://www.gmcbhavnagar.edu.in/images/hostel1.jpg",
            "image_source": "https://www.gmcbhavnagar.edu.in/hostel-facility.php"
        },
        "Government boys hostel (college level)": {
            "address": "Plot No. 26, Shivam-Ratan, near Dukhishyam Bapa Circle, Talaja Road, Bhavnagar",
            "rooms": "Government directory lists an approved strength of 125 students; current vacant beds and room sharing are not listed.",
            "facilities": "The government directory confirms this as a college-level boys’ hostel. It does not publish room, food, laundry or safety-facility details for this listing.",
            "admission": "The listing is maintained by the Gujarat Developing Castes Welfare department. Ask the department or hostel office for the current eligibility rules, application dates, document checklist and charges.",
            "rules": "Admission eligibility depends on the applicable government hostel scheme and current notice. Approved strength is not the same as current vacancy. Confirm all rules directly before travelling.",
            "image_url": "", "image_source": ""
        },
        "Government girls hostel": {
            "address": "Plot No. 255/A, Suryadeep Complex, opposite Ram Mantra Temple, next to Radheshyam Hospital, Talaja Road, Bhavnagar",
            "rooms": "Government directory lists an approved strength of 65 students; current vacant beds and room sharing are not listed.",
            "facilities": "The government directory confirms this as a girls’ hostel. It does not publish room, food, laundry or safety-facility details for this listing.",
            "admission": "The listing is maintained by the Gujarat Developing Castes Welfare department. Ask the department or hostel office for the current eligibility rules, application dates, document checklist and charges.",
            "rules": "Admission eligibility depends on the applicable government hostel scheme and current notice. Approved strength is not the same as current vacancy. Confirm all rules directly before travelling.",
            "image_url": "", "image_source": ""
        },
        "SNK Girls' College Hostel": {
            "address": "Shree Nandkunverba Kshatriya Kanya Vidyalaya Trust campus, Nilambaug Circle, Bhavnagar",
            "phone": "9427144017",
            "rooms": "The trust describes three separate hostel buildings for school and college girls; room capacity and sharing are not published on the hostel page.",
            "food": "The hostel describes an on-campus kitchen; students help prepare and serve food. Current meal plan and charges are not published.",
            "facilities": "Three hostel buildings across a 6.5-acre campus.\nCollege girls stay in Maatru Mandir, which also has prayer and study space.\nThe hostel describes morning physical training and activities including study, singing, dance, drama, yoga and karate.\nBrijraj Nandini Devi and Samyukta Kumari buildings house school girls; ask the trust for college accommodation details.",
            "admission": "The hostel page does not publish current fees, deposits, dates or an application checklist. Contact the trust directly to ask about college-student admission, total cost and available places.",
            "rules": "The school describes a strict discipline policy. Ask the trust for the current college-hostel rules, visiting hours and safety arrangements before applying.",
            "image_url": "https://snkkv.com/storage/uploads/654DD8043F23B.jpg\nhttps://snkkv.com/storage/uploads/654DD8293F6AB.jpg\nhttps://snkkv.com/storage/uploads/654DD8A788A83.jpg\nhttps://snkkv.com/storage/uploads/654DD86F794AA.jpg",
            "image_source": "https://snkkv.com/detail/page/38/hostel"
        },
        "Government Engineering College hostels": {
            "facilities": "The college publishes separate boys’ and girls’ hostel admission lists and hostel-in-charge details.\nRoom facilities, mess, laundry and room capacity are not described on the public notice page.",
            "admission": "The college publishes first-year hostel admission forms, allotment lists and semester fee notices.\nThe notice board includes 2026–27 first-year hostel admission and fee updates.\nFollow the latest notice for round, deadline, documents and payment instructions; old notices may no longer apply.",
            "rules": "Hostel seats are allotted through the college process and depend on availability. Contact the current hostel in-charge for eligibility and hostel rules; do not rely on older warden details without checking.",
            "image_url": "", "image_source": ""
        },
        "Shantilal Shah Engineering College boys hostel": {
            "facilities": "The current hostel page identifies the rector and a Block D warden.\nThe public page does not confirm room capacity, furniture, mess menu, laundry or other day-to-day facilities.",
            "admission": "The college publishes hostel admission-on-vacant-seat and semester-fee notices.\nCheck the newest notice for the eligible student years, application process, payment period and fees; published charges change by semester.",
            "rules": "Hostel admission is subject to seat allotment. Follow the current college hostel and anti-ragging notices and contact the hostel office about visiting, leave and safety rules.",
            "image_url": "", "image_source": ""
        },
        "Sir P.P. Institute of Science hostels": {
            "rooms": "Gujarat Common Admission Services lists 144 boys’ hostel places and 81 girls’ hostel places. It does not give room sharing or current vacancy details.",
            "facilities": "Separate boys’ and girls’ hostels are listed by Gujarat Common Admission Services.\nThe college profile also lists a library, laboratories, sports, playground, auditorium and gymnasium; those are college facilities, not a confirmed hostel amenity list.",
            "admission": "The public profile confirms hostel availability but does not publish hostel charges, deadlines, documents or room allotment steps. Contact the institute for the current hostel application process.",
            "rules": "Capacity is the published total strength, not vacant beds. Ask the institute about eligibility, allocation priority, hostel rules and safety arrangements.",
            "image_url": "", "image_source": ""
        },
        "Government girls hostel, Mahuva": {
            "rooms": "Government directory lists an approved strength of 55 students; room sharing and current vacancy are not shown.",
            "facilities": "The government directory confirms this as a girls’ hostel in Mahuva. It does not list rooms, meals, laundry or building amenities.",
            "admission": "Ask the Gujarat Developing Castes Welfare department or hostel office for current eligibility, application dates, required documents and charges.",
            "rules": "Admission depends on government scheme rules and available beds. The directory’s approved strength does not confirm a current vacancy.",
            "image_url": "", "image_source": ""
        },
        "Baxipanch girls hostel, Manar": {
            "rooms": "Government grant-in-aid directory lists an approved strength of 50 girls; current vacancy and room sharing are not published.",
            "facilities": "The district directory lists Gram Dakshinamurti Lok School as the host organisation. It does not publish the hostel’s room, food, laundry or safety details.",
            "admission": "Contact Gram Dakshinamurti Lok School or the Gujarat Developing Castes Welfare department to check current eligibility, application dates, documents and charges.",
            "rules": "Admission depends on the applicable government scheme and available beds. Ask the host organisation for current hostel rules and safety arrangements.",
            "image_url": "", "image_source": ""
        },
        "Baxipanch boys hostel, Manar": {
            "rooms": "Government grant-in-aid directory lists an approved strength of 83 boys; current vacancy and room sharing are not published.",
            "facilities": "The district directory lists Gram Dakshinamurti Lok School as the host organisation. It does not publish the hostel’s room, food, laundry or safety details.",
            "admission": "Contact Gram Dakshinamurti Lok School or the Gujarat Developing Castes Welfare department to check current eligibility, application dates, documents and charges.",
            "rules": "Admission depends on the applicable government scheme and available beds. Ask the host organisation for current hostel rules and safety arrangements.",
            "image_url": "", "image_source": ""
        },
        "Gyanmanjari Innovative University hostels": {
            "address": "Separate hostel locations listed by the university: boys near PM Awas / Hillpark Chokadi; girls near Gyanmanjari School, Kaliyabid, Bhavnagar.",
            "phone": "+91 90999 51160",
            "rooms": "University describes well-ventilated rooms with 5–6 students; confirm room allocation for your course.",
            "food": "The university admission site mentions meals; the current menu and charges are not published on the hostel information page.",
            "laundry": "Laundry is mentioned in the university admission FAQ; ask the hostel desk to confirm the current service and charge.",
            "facilities": "Separate boys’ and girls’ hostels.\nUniversity page describes study-friendly, well-ventilated rooms and CCTV.\nThe admission FAQ also mentions Wi-Fi, laundry and meals; confirm which amenities are included at each building.",
            "admission": "Call the university hostel desk at +91 75749 49494 or +91 90999 51160 to ask about applications, total fees, deposit, documents and current vacancies.",
            "rules": "The university describes CCTV and a study-friendly environment. Detailed leave, visitor and room rules are not published on the public page; request the current hostel handbook.",
            "image_url": "https://ggc.gmiu.edu.in/img/hostel1.jpg\nhttps://ggc.gmiu.edu.in/img/hostel2.jpg\nhttps://ggc.gmiu.edu.in/img/hostel3.jpg\nhttps://ggc.gmiu.edu.in/img/hostel4.jpg",
            "image_source": "https://ggc.gmiu.edu.in/"
        },
        "MKBU University student hostels": {
            "facilities": "The university lists separate hostel application forms for postgraduate students and undergraduate Arts, Science and Commerce students.\nRoom facilities and meal arrangements are not described on the public hostel forms page.",
            "admission": "MKBU publishes separate hostel forms for PG, UG Arts, UG Science and UG Commerce students.\nThe publicly listed forms include older academic years; contact the hostel office for the current form, deadline, fee and required documents.",
            "rules": "Eligibility depends on the student’s course and the hostel category. The public forms page does not list current room rules or vacancies; confirm these with the university before applying.",
            "image_url": "", "image_source": ""
        }
    }
    for hostel_name, values in hostel_enrichment.items():
        assignments=", ".join(f"{column}=?" for column in values)
        db.execute(f"UPDATE hostels SET {assignments}, updated_at=? WHERE name=?", (*values.values(), date.today().isoformat(), hostel_name))
    mkbu_id = db.execute("SELECT id FROM colleges WHERE name='Maharaja Krishnakumarsinhji Bhavnagar University'").fetchone()
    if mkbu_id:
        for name in ("B.A. programmes", "M.A. programmes", "B.Sc. programmes", "M.Sc. programmes", "B.Com. programmes", "B.B.A. / M.B.A. programmes", "B.Ed. / M.Ed. programmes", "LL.B.", "B.R.S. / M.R.S. and B.S.W. / M.S.W.", "B.C.A. / M.C.A."):
            if not db.execute("SELECT 1 FROM courses WHERE college_id=? AND name=?", (mkbu_id[0], name)).fetchone():
                db.execute("INSERT INTO courses(college_id,name,eligibility,fee,fee_period,academic_year) VALUES(?,?,?,'See current official fee schedule','See current official fee schedule','Check current admission year')", (mkbu_id[0], name, "Subjects vary by programme. Check the official course and current admission pages linked below."))
    db.execute("UPDATE courses SET eligibility='See the official course and current admission pages linked below; entry rules vary by programme and year.' WHERE eligibility LIKE 'Check current eligibility and admission requirements on the official course page:%'")
    course_entry_notes = [
        ("Government Engineering College, Bhavnagar", "For B.E. and M.E., use the current Gujarat ACPC admission notice. First-year and diploma-to-degree engineering have separate application routes; the notice sets the current qualifying criteria.", "https://gujacpc.admissions.nic.in/"),
        ("Shantilal Shah Engineering College", "The published course page lists B.E., M.E. and part-time PDDC programmes. Engineering admissions use the current Gujarat ACPC notice; confirm route and eligibility for your course.", "https://gujacpc.admissions.nic.in/"),
        ("Government Medical College, Bhavnagar", "MBBS admission uses NEET-UG and current counselling rules. Postgraduate admission uses the applicable NEET-PG counselling route. Check the college’s current admission notice for the course and year.", "https://www.gmcbhavnagar.edu.in/"),
        ("Samaldas Arts College", "The college lists Arts and Humanities subjects. Subject combinations, eligibility and application steps depend on the current college / GCAS admission notice.", "https://www.samaldasartscollege.org/Courses.aspx"),
        ("Sir P.P. Institute of Science", "The college lists a three-year B.Sc. with science subjects and a two-year M.Sc. in Industrial Chemistry. Check the current GCAS and college notices for subject combinations and entry requirements.", "https://sirppscience.edu.in/courses.php"),
        ("Maharaja Krishnakumarsinhji Bhavnagar University", "MKBU lists degree families and department courses. Subjects, prerequisites and admissions vary by department; use the current department and admission notices.", "https://www.mkbhavuni.edu.in/mkbhavuniweb/courses.php"),
        ("Gyanmanjari Innovative University", "This is a broad study-area listing. The university’s live course catalogue gives each programme’s name, duration and published intake; check the matching course page for entry criteria and fees.", "https://admission.gmiu.edu.in/courses-offered"),
        ("Parekh Colleges, Mahuva", "The group listing covers several constituent colleges. See each named programme below for duration, entry criteria and the published 2026–27 annual tuition; confirm charges and current admission status with the college.", "https://sbpedutrust.org/programs/")
    ]
    for college_name, entry_note, course_source in course_entry_notes:
        college_id = colleges_by_name.get(college_name)
        if college_id:
            db.execute("UPDATE courses SET eligibility=?,course_source=? WHERE college_id=? AND eligibility='See the official course and current admission pages linked below; entry rules vary by programme and year.'",
                       (entry_note, course_source, college_id))
    db.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('catalogue_seeded','yes')")
    init_area_tables(db)
    db.commit()

@app.before_request
def language():
    if request.args.get("lang") in ("en", "gu"): session["lang"] = request.args["lang"]
    g.lang = session.get("lang", "en")

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"): flash("Please sign in to use this feature.", "info"); return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

def admin_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if session.get("role") != "admin": abort(403)
        return fn(*args, **kwargs)
    return wrapped

@app.context_processor
def shared():
    def language_url():
        endpoint = request.endpoint or "home"
        try:
            return url_for(endpoint, **(request.view_args or {}), lang="gu" if g.lang == "en" else "en")
        except (TypeError, ValueError):
            return url_for("home", lang="gu" if g.lang == "en" else "en")
    return {"t": lambda en, gu: gu if getattr(g,"lang","en")=="gu" else en,
            "language_url": language_url,
            "wa_link": lambda message="": "https://wa.me/919376311189?text="+quote(message),
            "current_year": date.today().year}

@app.route("/")
def home():
    db=get_db(); q=request.args.get("q","").strip()
    colleges=db.execute("SELECT * FROM colleges WHERE status='approved' AND (name LIKE ? OR area LIKE ? OR description LIKE ?) ORDER BY id LIMIT 5",(f"%{q}%",)*3).fetchall() if q else db.execute("SELECT * FROM colleges WHERE status='approved' ORDER BY id LIMIT 3").fetchall()
    hostels=db.execute("SELECT * FROM hostels WHERE status='approved' ORDER BY id LIMIT 3").fetchall()
    deadlines=db.execute("SELECT * FROM deadlines WHERE status='approved' ORDER BY closing_date LIMIT 3").fetchall()
    return render_template("home.html",colleges=colleges,hostels=hostels,deadlines=deadlines,q=q)

@app.route("/search")
def search():
    q=request.args.get("q","").strip(); scope=request.args.get("scope","all")
    if scope not in ("all","college","hostel","course","resource"): scope="all"
    like=f"%{q}%"; db=get_db()
    colleges=db.execute("SELECT * FROM colleges WHERE status='approved' AND (name LIKE ? OR area LIKE ? OR description LIKE ?) ORDER BY name",(like,like,like)).fetchall() if scope in ("all","college") else []
    hostels=db.execute("SELECT * FROM hostels WHERE status='approved' AND (name LIKE ? OR area LIKE ? OR address LIKE ? OR notes LIKE ?) ORDER BY name",(like,like,like,like)).fetchall() if scope in ("all","hostel") else []
    courses=db.execute("SELECT courses.*,colleges.name AS college_name,colleges.id AS college_id FROM courses JOIN colleges ON colleges.id=courses.college_id WHERE colleges.status='approved' AND courses.name LIKE ? ORDER BY courses.name",(like,)).fetchall() if scope in ("all","course") else []
    resources=db.execute("SELECT * FROM resources WHERE status='approved' AND rights_confirmed=1 AND (title LIKE ? OR subject LIKE ? OR course LIKE ?) ORDER BY title",(like,like,like)).fetchall() if scope in ("all","resource") else []
    tutors=db.execute("SELECT * FROM tutors WHERE status='approved' AND (name LIKE ? OR subjects LIKE ? OR area LIKE ?) ORDER BY name",(like,like,like)).fetchall() if scope == "all" else []
    return render_template("search_results.html",q=q,scope=scope,colleges=colleges,hostels=hostels,courses=courses,resources=resources,tutors=tutors)

@app.route("/colleges")
def colleges():
    q=request.args.get("q","").strip(); area=request.args.get("area","").strip()
    rows=get_db().execute("SELECT * FROM colleges WHERE status='approved' AND (name LIKE ? OR description LIKE ?) AND area LIKE ? ORDER BY name",(f"%{q}%",f"%{q}%",f"%{area}%")).fetchall()
    areas=[r[0] for r in get_db().execute("SELECT DISTINCT area FROM colleges WHERE area IS NOT NULL ORDER BY area")]
    return render_template("directory.html",kind="colleges",items=rows,q=q,areas=areas,selected_area=area,suitability_options=[],selected_suitability="")

@app.route("/colleges/<int:item_id>")
def college_detail(item_id):
    db=get_db(); item=db.execute("SELECT * FROM colleges WHERE id=? AND status='approved'",(item_id,)).fetchone()
    if not item: abort(404)
    courses=db.execute("SELECT * FROM courses WHERE college_id=?",(item_id,)).fetchall()
    reviews=db.execute("SELECT rating,body,created_at FROM reviews WHERE target_type='college' AND target_id=? AND status='approved' ORDER BY id DESC",(item_id,)).fetchall()
    return render_template("detail.html",kind="college",item=item,courses=courses,reviews=reviews)

@app.route("/hostels")
def hostels():
    q=request.args.get("q","").strip(); area=request.args.get("area","").strip(); suitability=request.args.get("suitability","").strip()
    db=get_db(); rows=db.execute("SELECT * FROM hostels WHERE status='approved' AND (name LIKE ? OR area LIKE ? OR address LIKE ?) AND area LIKE ? AND suitability LIKE ? ORDER BY name",(f"%{q}%",)*3+(f"%{area}%",f"%{suitability}%")).fetchall()
    areas=[r[0] for r in db.execute("SELECT DISTINCT area FROM hostels WHERE status='approved' AND area IS NOT NULL AND area<>'' ORDER BY area")]
    suitability_options=[r[0] for r in db.execute("SELECT DISTINCT suitability FROM hostels WHERE status='approved' AND suitability IS NOT NULL AND suitability<>'' ORDER BY suitability")]
    return render_template("directory.html",kind="hostels",items=rows,q=q,areas=areas,selected_area=area,suitability_options=suitability_options,selected_suitability=suitability)

@app.route("/hostels/<int:item_id>")
def hostel_detail(item_id):
    db=get_db(); item=db.execute("SELECT * FROM hostels WHERE id=? AND status='approved'",(item_id,)).fetchone()
    if not item: abort(404)
    reviews=db.execute("SELECT rating,body,created_at FROM reviews WHERE target_type='hostel' AND target_id=? AND status='approved' ORDER BY id DESC",(item_id,)).fetchall()
    return render_template("detail.html",kind="hostel",item=item,courses=[],reviews=reviews)

@app.route("/transport")
def transport():
    rows=get_db().execute("SELECT * FROM transport WHERE status='approved' ORDER BY provider").fetchall()
    route_places = [
        {"id":"samaldas","category":"college","label":"College","name":"Samaldas Arts College","lat":21.75678,"lon":72.14214,"route":"BMC City Bus — Route 8","stop":"Samaldas College","note":"The BMC route map names a stop at Samaldas College. Pin uses the mapped college location.","map_url":"https://www.openstreetmap.org/?mlat=21.75678&mlon=72.14214#map=17/21.75678/72.14214","location_source":"https://www.openstreetmap.org/?mlat=21.75678&mlon=72.14214#map=17/21.75678/72.14214","route_source":"https://www.bmcgujarat.com/media/rgtnc2gx/routes.pdf"},
        {"id":"ssgec-college","category":"college","label":"College","name":"Shantilal Shah Engineering College","lat":21.704302,"lon":72.126313,"route":"BMC City Bus — Route 8","stop":"Shantilal Shah College","note":"The BMC route map names the college as Route 8's destination. The marker is the published BMC bus-stop point at the campus entrance.","map_url":"https://www.openstreetmap.org/?mlat=21.704302&mlon=72.126313#map=17/21.704302/72.126313","location_source":"https://bmcgujarat.com/media/suaomu5h/bas-stop-3.pdf#page=147","route_source":"https://www.bmcgujarat.com/media/rgtnc2gx/routes.pdf"},
        {"id":"ssgec-hostel","category":"hostel","label":"Hostel","name":"Shantilal Shah Engineering College boys hostel","lat":21.704302,"lon":72.126313,"route":"BMC City Bus — Route 8","stop":"Shantilal Shah College","note":"The hostel is listed on the Sidsar college campus. This pin is the campus bus stop, not a surveyed hostel-block entrance.","map_url":"https://www.openstreetmap.org/?mlat=21.704302&mlon=72.126313#map=17/21.704302/72.126313","location_source":"https://bmcgujarat.com/media/suaomu5h/bas-stop-3.pdf#page=147","route_source":"https://www.bmcgujarat.com/media/rgtnc2gx/routes.pdf"},
        {"id":"barton-library","category":"library","label":"Library","name":"Barton Library","lat":21.77819,"lon":72.14981,"route":"BMC City Bus — Route 13","stop":"Haluriya Chowk","note":"Route 13 lists Haluriya Chowk. Its mapped junction point is about 250 m straight-line from Barton Library; check the walking route before travelling.","map_url":"https://www.openstreetmap.org/?mlat=21.77819&mlon=72.14981#map=18/21.77819/72.14981","location_source":"https://www.openstreetmap.org/?mlat=21.77819&mlon=72.14981#map=18/21.77819/72.14981","stop_location_source":"https://gil.gujarat.gov.in/tendercms/TenderDocs/2023116145431371.pdf#page=59","route_source":"https://www.bmcgujarat.com/media/rgtnc2gx/routes.pdf"}
    ]
    map_markers = [
        {"id":p["id"],"lat":p["lat"],"lon":p["lon"],"categories":[p["category"]],"name":p["name"],"route":p["route"],"stop":p["stop"],"note":p["note"],"map_url":p["map_url"],"location_source":p["location_source"],"stop_location_source":p.get("stop_location_source"),"route_source":p["route_source"]}
        for p in (route_places[0], route_places[3])
    ]
    map_markers.insert(1,{"id":"ssgec-campus","place_ids":["ssgec-college","ssgec-hostel"],"lat":route_places[1]["lat"],"lon":route_places[1]["lon"],"categories":["college","hostel"],"name":"Shantilal Shah Engineering College and campus hostel","route":route_places[1]["route"],"stop":route_places[1]["stop"],"note":"College and hostel refer to the same campus location. The pin is the campus bus stop; the hostel block is not separately mapped.","map_url":route_places[1]["map_url"],"location_source":route_places[1]["location_source"],"route_source":route_places[1]["route_source"]})
    return render_template("transport.html",items=rows,route_places=route_places,map_markers=map_markers)

@app.route("/tutors")
def tutors():
    rows=get_db().execute("SELECT * FROM tutors WHERE status='approved' ORDER BY name").fetchall()
    return render_template("simple_list.html",title="Tutors",items=rows,empty="No Bhavnagar tutor profiles have been checked and approved yet. We do not publish unverified names or fees.")

@app.route("/resources")
def resources():
    rows=get_db().execute("SELECT * FROM resources WHERE status='approved' AND rights_confirmed=1 ORDER BY title").fetchall()
    return render_template("simple_list.html",title="Study resources",items=rows,empty="No approved study resources are listed yet.")

@app.route("/scholarships")
def scholarships():
    rows=get_db().execute("SELECT * FROM deadlines WHERE status='approved' ORDER BY closing_date").fetchall()
    return render_template("scholarships.html",items=rows,today=date.today().isoformat())

@app.route("/local-help")
def local_help():
    db=get_db(); category=request.args.get("category","").strip()
    categories=[row[0] for row in db.execute("SELECT DISTINCT category FROM facilities WHERE status='approved' AND category IS NOT NULL AND category<>'' ORDER BY category")]
    items=db.execute("SELECT * FROM facilities WHERE status='approved' AND (?='' OR category=?) ORDER BY category,name",(category,category)).fetchall()
    return render_template("local_help.html",items=items,categories=categories,selected_category=category)

@app.route("/calculator")
def calculator(): return render_template("calculator.html")

@app.route("/compare")
def compare():
    db=get_db(); return render_template("compare.html",colleges=db.execute("SELECT * FROM colleges WHERE status='approved'").fetchall(),hostels=db.execute("SELECT * FROM hostels WHERE status='approved'").fetchall())

@app.route("/commute")
def commute():
    db=get_db(); colleges=db.execute("SELECT id,name,area,address,phone FROM colleges WHERE status='approved' ORDER BY name").fetchall()
    hostels=db.execute("SELECT id,name,area,address,phone FROM hostels WHERE status='approved' ORDER BY name").fetchall()
    college=next((item for item in colleges if str(item["id"])==request.args.get("college")),None)
    hostel=next((item for item in hostels if str(item["id"])==request.args.get("hostel")),None)
    matches=[]
    if college and hostel and college["area"] and hostel["area"]:
        for route in db.execute("SELECT * FROM transport WHERE status='approved' ORDER BY provider").fetchall():
            origin=(route["origin"] or "").strip().casefold(); destination=(route["destination"] or "").strip().casefold()
            if ((origin==college["area"].strip().casefold() and destination==hostel["area"].strip().casefold()) or
                    (origin==hostel["area"].strip().casefold() and destination==college["area"].strip().casefold())): matches.append(route)
    map_url=None
    if (college and hostel and college["address"] and hostel["address"] and
            college["address"].strip().casefold() not in ("not provided", "not confirmed") and
            hostel["address"].strip().casefold() not in ("not provided", "not confirmed")):
        map_url="https://www.google.com/maps/dir/?api=1&origin="+quote(college["address"])+"&destination="+quote(hostel["address"])
    return render_template("commute.html",colleges=colleges,hostels=hostels,college=college,hostel=hostel,routes=matches,map_url=map_url)

@app.get("/api/compare")
def compare_data():
    kind=request.args.get("kind",""); raw=request.args.get("ids","")
    if kind not in ("college","hostel"): abort(400)
    try: ids=[int(value) for value in raw.split(",") if value]
    except ValueError: abort(400)
    if len(ids) not in (2,3) or len(set(ids))!=len(ids) or any(value<1 for value in ids): abort(400)
    db=get_db(); marks=','.join('?' for _ in ids)
    if kind=="college":
        fetched=db.execute(f"SELECT * FROM colleges WHERE status='approved' AND id IN ({marks})",ids).fetchall()
        if len(fetched)!=len(ids): abort(404)
        rows_by_id={row["id"]:row for row in fetched}
        rows=[rows_by_id[value] for value in ids]
        items=[]
        for row in rows:
            courses=db.execute("SELECT name,eligibility,fee,fee_period,academic_year FROM courses WHERE college_id=? ORDER BY name",(row["id"],)).fetchall()
            course_names=[course["name"] for course in courses]
            course_details=[f"{course['name']} — Entry: {course['eligibility'] or 'Not provided'} — Fees: {course['fee'] or 'Not provided'} ({course['fee_period'] or 'period not provided'}); year: {course['academic_year'] or 'not provided'}" for course in courses]
            items.append({"name":row["name"],"details_url":url_for("college_detail",item_id=row["id"]),"Institution type":row["type"] or "Not provided","Area":row["area"] or "Not provided","Address":row["address"] or "Not provided","About":row["description"] or "Not provided","Suitable for":row["suitability"] or "Not specified","Courses":course_names or ["Not provided"],"Course entry & fees":course_details or ["Not provided"],"Official site":row["website"] or "Not provided"})
    else:
        fetched=db.execute(f"SELECT * FROM hostels WHERE status='approved' AND id IN ({marks})",ids).fetchall()
        if len(fetched)!=len(ids): abort(404)
        rows_by_id={row["id"]:row for row in fetched}
        rows=[rows_by_id[value] for value in ids]
        items=[{"name":row["name"],"details_url":url_for("hostel_detail",item_id=row["id"]),"Area":row["area"] or "Not provided","Address":row["address"] or "Not provided","Suitable for":row["suitability"] or "Not specified","Rent":row["rent"] or "Not provided","Deposit":row["deposit"] or "Not provided","Rooms":row["rooms"] or "Not provided","Food & meals":row["food"] or "Not provided","Laundry":row["laundry"] or "Not provided","Availability":row["availability"] or "Not confirmed"} for row in rows]
    return jsonify({"kind":kind,"items":items})

@app.route("/contact",methods=["GET","POST"])
def contact():
    if request.method=="POST":
        name=request.form.get("name","").strip(); msg=request.form.get("message","").strip()
        if name and msg and len(msg)<=4000:
            get_db().execute("INSERT INTO contacts(name,method,subject,message) VALUES(?,?,?,?)",(name,request.form.get("method",""),request.form.get("subject",""),msg)); get_db().commit(); flash("Your message has been received.","success"); return redirect(url_for("contact"))
        flash("Please add your name and a message (up to 4,000 characters).","error")
    return render_template("contact.html")

@app.route("/about")
def about(): return render_template("info.html",title="About the Help Hub",content="A simple local directory for students and families exploring colleges, accommodation and student services around Bhavnagar. Listings are informational; confirm current details directly with each institution or provider.")

@app.route("/privacy")
def privacy(): return render_template("info.html",title="Privacy",content="We collect only details submitted through forms and accounts. Contact messages are visible only to authorised administrators. Passwords are stored as secure hashes. Ask the administrator to correct or remove your information.")

@app.route("/terms")
def terms(): return render_template("info.html",title="Terms and disclaimer",content="Information is shared for general guidance. It does not guarantee admission, accommodation, service availability, prices or provider quality. Confirm current information with the official institution or service. This site does not take bookings or payments.")

@app.route("/report",methods=["GET","POST"])
def report():
    if request.method=="POST":
        name=request.form.get("name","").strip(); details=request.form.get("details","").strip()
        if name and details:
            get_db().execute("INSERT INTO submissions(user_id,kind,name,details) VALUES(?,?,?,?)",(session.get("user_id"),request.form.get("kind","correction"),name,details)); get_db().commit(); flash("Thanks. Your suggestion is waiting for review.","success"); return redirect(url_for("report"))
        flash("Please complete all fields.","error")
    return render_template("report.html",prefill_name=request.args.get("name", "").strip()[:150],prefill_kind=request.args.get("kind", "correction"))

@app.route("/register",methods=["GET","POST"])
def register():
    referral_code = request.args.get("ref", "").strip().upper()
    if request.method=="POST":
        name=request.form.get("name","").strip(); email=request.form.get("email","").strip().lower(); password=request.form.get("password","")
        referral_code=request.form.get("referral_code","").strip().upper()
        if not name or "@" not in email or len(password)<10: flash("Enter a name, valid email and password with at least 10 characters.","error")
        else:
            try:
                db=get_db(); referrer=db.execute("SELECT id FROM users WHERE referral_code=? AND role='student'",(referral_code,)).fetchone() if referral_code else None
                if referral_code and not referrer: flash("That invite code was not recognised. Your account will still be created without referral tracking.","info")
                cur=db.execute("INSERT INTO users(name,email,password_hash,referred_by) VALUES(?,?,?,?)",(name,email,generate_password_hash(password),referrer["id"] if referrer else None))
                new_user_id=cur.lastrowid
                db.execute("UPDATE users SET referral_code=? WHERE id=?",("BH"+secrets.token_hex(4).upper(),new_user_id))
                if referrer:
                    db.execute("INSERT INTO referrals(referrer_id,referred_user_id,code) VALUES(?,?,?)",(referrer["id"],new_user_id,referral_code))
                db.commit(); session.update(user_id=new_user_id,name=name,role="student"); return redirect(url_for("dashboard"))
            except sqlite3.IntegrityError: flash("That email is already registered.","error")
    return render_template("auth.html",mode="register",referral_code=referral_code)

@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        user=get_db().execute("SELECT * FROM users WHERE email=?",(request.form.get("email","").strip().lower(),)).fetchone()
        if user and check_password_hash(user["password_hash"],request.form.get("password","")):
            session.clear(); session.update(user_id=user["id"],name=user["name"],role=user["role"]); return redirect(url_for("admin" if user["role"]=="admin" else "dashboard"))
        flash("Email or password was not recognised.","error")
    return render_template("auth.html",mode="login")

@app.post("/logout")
def logout(): session.clear(); return redirect(url_for("home"))

@app.route("/dashboard")
@login_required
def dashboard():
    db=get_db(); saved=db.execute("SELECT * FROM favourites WHERE user_id=?",(session["user_id"],)).fetchall(); fav=[]
    for entry in saved:
        table="colleges" if entry["target_type"]=="college" else "hostels" if entry["target_type"]=="hostel" else None
        if table:
            listing=db.execute(f"SELECT id,name FROM {table} WHERE id=? AND status='approved'",(entry["target_id"],)).fetchone()
            if listing:
                endpoint="college_detail" if table=="colleges" else "hostel_detail"
                fav.append({"kind":entry["target_type"],"id":listing["id"],"name":listing["name"],"url":url_for(endpoint,item_id=listing["id"])})
    submissions=db.execute("SELECT * FROM submissions WHERE user_id=? ORDER BY id DESC",(session["user_id"],)).fetchall()
    reviews=db.execute("SELECT * FROM reviews WHERE user_id=? ORDER BY id DESC",(session["user_id"],)).fetchall()
    preferences=db.execute("SELECT * FROM user_preferences WHERE user_id=?",(session["user_id"],)).fetchone()
    if not preferences: preferences={"scholarship_reminders":1,"listing_updates":1}
    deadlines=db.execute("SELECT * FROM deadlines WHERE status='approved' AND closing_date>=? ORDER BY closing_date LIMIT 5",(date.today().isoformat(),)).fetchall() if preferences["scholarship_reminders"] else []
    return render_template("dashboard.html",favourites=fav,submissions=submissions,reviews=reviews,preferences=preferences,deadlines=deadlines)

@app.post("/preferences/reminders")
@login_required
def save_preferences():
    db=get_db(); db.execute("INSERT INTO user_preferences(user_id,scholarship_reminders,listing_updates) VALUES(?,?,?) ON CONFLICT(user_id) DO UPDATE SET scholarship_reminders=excluded.scholarship_reminders,listing_updates=excluded.listing_updates,updated_at=CURRENT_TIMESTAMP",(session["user_id"],int(request.form.get("scholarship_reminders")=="on"),int(request.form.get("listing_updates")=="on"))); db.commit()
    flash("Reminder preferences saved.","success"); return redirect(url_for("dashboard"))

@app.post("/favourite/<kind>/<int:item_id>")
@login_required
def favourite(kind,item_id):
    if kind not in ("college","hostel"): abort(400)
    db=get_db(); db.execute("INSERT OR IGNORE INTO favourites(user_id,target_type,target_id) VALUES(?,?,?)",(session["user_id"],kind,item_id)); db.commit(); flash("Saved to your favourites.","success"); return redirect(request.referrer or url_for("dashboard"))

@app.post("/favourite/<kind>/<int:item_id>/remove")
@login_required
def remove_favourite(kind,item_id):
    if kind not in ("college","hostel"): abort(400)
    db=get_db(); db.execute("DELETE FROM favourites WHERE user_id=? AND target_type=? AND target_id=?",(session["user_id"],kind,item_id)); db.commit(); flash("Removed from your favourites.","success"); return redirect(url_for("dashboard"))

@app.route("/reviews/<kind>/<int:item_id>",methods=["GET","POST"])
@login_required
def review(kind,item_id):
    if kind not in ("college","hostel"): abort(404)
    if request.method=="POST":
        try: rating=int(request.form.get("rating","0"))
        except ValueError: rating=0
        body=request.form.get("body","").strip()
        if rating not in range(1,6) or not body or len(body)>1500: flash("Choose a rating and write up to 1,500 characters.","error")
        else:
            get_db().execute("INSERT INTO reviews(user_id,target_type,target_id,rating,body) VALUES(?,?,?,?,?)",(session["user_id"],kind,item_id,rating,body)); get_db().commit(); flash("Your review is pending moderator approval.","success"); return redirect(url_for("dashboard"))
    return render_template("review.html",kind=kind,item_id=item_id)

@app.route("/admin")
@admin_required
def admin():
    db=get_db(); counts={table:db.execute(f"SELECT COUNT(*) FROM {table} WHERE status='pending'").fetchone()[0] for table in ("submissions","reviews")}
    counts["contacts"]=db.execute("SELECT COUNT(*) FROM contacts").fetchone()[0]
    reward={row["key"]:row["value"] for row in db.execute("SELECT * FROM app_settings")}
    return render_template("admin.html",counts=counts,contacts=db.execute("SELECT * FROM contacts ORDER BY CASE status WHEN 'new' THEN 0 ELSE 1 END,id DESC").fetchall(),submissions=db.execute("SELECT * FROM submissions ORDER BY id DESC").fetchall(),reviews=db.execute("SELECT * FROM reviews ORDER BY id DESC").fetchall(),colleges=db.execute("SELECT * FROM colleges ORDER BY id").fetchall(),hostels=db.execute("SELECT * FROM hostels ORDER BY id").fetchall(),referrals=db.execute("SELECT r.*,u.name AS referrer_name,n.name AS referred_name FROM referrals r JOIN users u ON u.id=r.referrer_id JOIN users n ON n.id=r.referred_user_id ORDER BY r.id DESC").fetchall(),reward=reward)

@app.post("/admin/contact/<int:contact_id>/status")
@admin_required
def contact_status(contact_id):
    status=request.form.get("status", "")
    if status not in ("new", "handled"): abort(400)
    db=get_db()
    if not db.execute("SELECT 1 FROM contacts WHERE id=?",(contact_id,)).fetchone(): abort(404)
    db.execute("UPDATE contacts SET status=? WHERE id=?",(status,contact_id))
    db.execute("INSERT INTO audit_log(admin_id,action,item_type,item_id) VALUES(?,?,?,?)",(session["user_id"],status,"contact",contact_id))
    db.commit(); flash("Contact message status updated.","success"); return redirect(url_for("admin"))

@app.route("/admin/listing/new",methods=["GET","POST"])
@admin_required
def new_listing():
    if request.method=="POST":
        kind=request.form.get("kind"); name=request.form.get("name","").strip(); area=request.form.get("area","").strip()
        if kind not in ("college","hostel") or not name or not area:
            flash("Choose a listing type and enter its name and area.","error")
        else:
            db=get_db(); today=date.today().isoformat()
            if kind=="college":
                db.execute("INSERT INTO colleges(name,type,description,area,address,phone,website,suitability,source,updated_at,status) VALUES(?,?,?,?,?,?,?,?,?,?, 'approved')",
                  (name,request.form.get("type",""),request.form.get("description",""),area,request.form.get("address",""),request.form.get("phone",""),request.form.get("website",""),request.form.get("suitability","Not specified"),request.form.get("source",""),today))
            else:
                db.execute("INSERT INTO hostels(name,area,address,phone,website,suitability,rent,deposit,rooms,food,laundry,availability,notes,source,updated_at,status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'approved')",
                  (name,area,request.form.get("address",""),request.form.get("phone",""),request.form.get("website",""),request.form.get("suitability","Not specified"),request.form.get("rent","Not provided"),request.form.get("deposit","Not provided"),request.form.get("rooms","Not provided"),request.form.get("food","Not provided"),request.form.get("laundry","Not provided"),"Not confirmed",request.form.get("description",""),request.form.get("source",""),today))
            item_id=db.execute("SELECT last_insert_rowid()").fetchone()[0]
            db.execute("INSERT INTO audit_log(admin_id,action,item_type,item_id) VALUES(?,?,?,?)",(session["user_id"],"created",kind,item_id)); db.commit()
            flash("Listing added. It is public and not verified until an administrator records a check.","success"); return redirect(url_for("admin"))
    return render_template("listing_form.html")

@app.cli.command("create-admin")
def create_admin():
    """Create an administrator account using interactive prompts."""
    import getpass
    name=input("Administrator name: ").strip(); email=input("Administrator email: ").strip().lower(); password=getpass.getpass("Password (10+ characters): ")
    if not name or "@" not in email or len(password)<10: raise SystemExit("Enter a name, valid email, and password of at least 10 characters.")
    db=get_db()
    try:
        db.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,'admin')",(name,email,generate_password_hash(password))); db.commit()
    except sqlite3.IntegrityError: raise SystemExit("That email is already registered.")
    print("Administrator account created.")

@app.post("/admin/moderate/<table>/<int:item_id>")
@admin_required
def moderate(table,item_id):
    if table not in ("submissions","reviews"): abort(404)
    status=request.form.get("status")
    if status not in ("approved","rejected"): abort(400)
    db=get_db(); db.execute(f"UPDATE {table} SET status=? WHERE id=?",(status,item_id)); db.execute("INSERT INTO audit_log(admin_id,action,item_type,item_id) VALUES(?,?,?,?)",(session["user_id"],status,table,item_id)); db.commit(); flash("Record updated.","success"); return redirect(url_for("admin"))

@app.post("/admin/listing/<kind>/<int:item_id>")
@admin_required
def listing_status(kind,item_id):
    if kind not in ("colleges","hostels"): abort(404)
    status=request.form.get("status")
    if status not in ("approved","inactive"): abort(400)
    db=get_db(); verified=date.today().isoformat() if request.form.get("verify")=="yes" else None
    if verified: db.execute(f"UPDATE {kind} SET status=?,verified_at=?,updated_at=? WHERE id=?",(status,verified,verified,item_id))
    else: db.execute(f"UPDATE {kind} SET status=?,updated_at=? WHERE id=?",(status,date.today().isoformat(),item_id))
    db.execute("INSERT INTO audit_log(admin_id,action,item_type,item_id) VALUES(?,?,?,?)",(session["user_id"],status,kind,item_id)); db.commit(); return redirect(url_for("admin"))

@app.route("/referrals")
@login_required
def referrals():
    db=get_db(); user=db.execute("SELECT referral_code FROM users WHERE id=?",(session["user_id"],)).fetchone()
    records=db.execute("SELECT r.*,u.name AS referred_name FROM referrals r JOIN users u ON u.id=r.referred_user_id WHERE r.referrer_id=? ORDER BY r.id DESC",(session["user_id"],)).fetchall()
    reward={row["key"]:row["value"] for row in db.execute("SELECT * FROM app_settings")}
    return render_template("referrals.html",code=user["referral_code"],share_url=url_for("register",ref=user["referral_code"],_external=True),records=records,reward=reward)

@app.post("/admin/referrals/config")
@admin_required
def referral_config():
    reward_type=request.form.get("reward_type","").strip()[:40]; reward_value=request.form.get("reward_value","").strip()[:100]
    db=get_db()
    for key,value in (("referral_reward_type",reward_type),("referral_reward_value",reward_value)):
        db.execute("INSERT INTO app_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(key,value))
    db.execute("INSERT INTO audit_log(admin_id,action,item_type,item_id) VALUES(?,?,?,?)", (session["user_id"],"updated","referral settings",None))
    db.commit(); flash("Referral reward settings saved.","success"); return redirect(url_for("admin"))

@app.post("/admin/referrals/<int:referral_id>/status")
@admin_required
def referral_status(referral_id):
    status=request.form.get("status")
    if status not in ("pending","qualified","reward_approved","rejected"): abort(400)
    db=get_db(); reward={row["key"]:row["value"] for row in db.execute("SELECT * FROM app_settings")}
    if status=="reward_approved" and not (reward.get("referral_reward_type") and reward.get("referral_reward_value")):
        flash("Configure and publish a reward before approving one.","error"); return redirect(url_for("admin"))
    cur=db.execute("UPDATE referrals SET status=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",(status,referral_id))
    if not cur.rowcount: abort(404)
    db.execute("INSERT INTO audit_log(admin_id,action,item_type,item_id) VALUES(?,?,?,?)",(session["user_id"],status,"referral",referral_id)); db.commit(); flash("Referral status updated.","success"); return redirect(url_for("admin"))

@app.route("/service-worker.js")
def service_worker():
    from flask import make_response
    response=make_response(render_template("sw.js")); response.headers["Content-Type"]="application/javascript"; response.headers["Service-Worker-Allowed"]="/"; return response

@app.errorhandler(403)
def forbidden(_): return render_template("info.html",title="Access restricted",content="This page is only available to authorised administrators."),403

@app.errorhandler(404)
def not_found(_): return render_template("info.html",title="Page not found",content="We could not find that page. Use the navigation to continue."),404

from area_query import init_area_tables, register_area_query
register_area_query(app, get_db, admin_required)

with app.app_context(): init_db()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG")=="1")
