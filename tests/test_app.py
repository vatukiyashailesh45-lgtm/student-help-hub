"""Integration checks for public, student, and administrator flows."""
import os
import tempfile
import unittest

import app as hub


class StudentHelpHubTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.old_db = hub.DB_PATH
        hub.DB_PATH = os.path.join(self.temp_dir.name, "test.sqlite3")
        hub.app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SECRET_KEY="test-key-only")
        with hub.app.app_context():
            hub.init_db()
            db = hub.get_db()
            first = db.execute("SELECT id FROM colleges ORDER BY id LIMIT 1").fetchone()[0]
            db.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,'admin')", ("Test Admin", "admin@example.test", hub.generate_password_hash("test-admin-password")))
            db.commit()
            self.college_id = first
            self.hostel_id = db.execute("SELECT id FROM hostels ORDER BY id LIMIT 1").fetchone()[0]
        self.client = hub.app.test_client()

    def tearDown(self):
        hub.DB_PATH = self.old_db
        self.temp_dir.cleanup()

    def test_public_pages_render(self):
        paths = ["/", "/colleges", "/hostels", "/transport", "/tutors", "/resources", "/scholarships", "/local-help", "/calculator", "/compare", "/commute", "/contact", "/about", "/privacy", "/terms", "/report", "/register", "/login", "/service-worker.js", "/search?q=engineering"]
        for path in paths:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/referrals").status_code, 302)
        self.assertEqual(self.client.get(f"/colleges/{self.college_id}").status_code, 200)
        hostel_detail=self.client.get(f"/hostels/{self.hostel_id}")
        self.assertEqual(hostel_detail.status_code, 200)
        self.assertIn(b"Facilities, applying and rules",hostel_detail.data)
        self.assertIn(b"gmcbhavnagar.edu.in/images/hostel1.jpg",hostel_detail.data)

    def test_search_directories_and_local_details(self):
        self.assertIn(b"Government Engineering College", self.client.get("/search?q=Engineering&scope=college").data)
        self.assertIn(b"B.E. Civil Engineering", self.client.get("/search?q=Engineering&scope=course").data)
        transport=self.client.get("/transport")
        self.assertIn(b"GSRTC", transport.data)
        self.assertIn(b"Street map of Bhavnagar", transport.data)
        self.assertIn(b"View origin and destination on map", transport.data)
        self.assertIn(b"Barton Library", self.client.get("/local-help").data)
        filtered=self.client.get("/local-help?category=Library")
        self.assertIn(b"Barton Library",filtered.data)
        self.assertNotIn(b"GSRTC Bhavnagar Bus Station",filtered.data)
        self.assertIn(b"SWAYAM", self.client.get("/resources").data)
        self.assertIn(b"Government Engineering College hostels", self.client.get("/hostels").data)
        self.assertIn(b"Accommodation for", self.client.get("/hostels").data)
        hostel=self.client.get("/hostels",query_string={"area":"Sidsar"})
        self.assertIn(b"Sidsar",hostel.data)
        self.assertIn(b"Last updated:",hostel.data)

    def test_area_query_and_content_management(self):
        self.assertEqual(self.client.get("/explore-area").status_code, 200)
        self.assertIn(b"No information available", self.client.get("/explore-area?area=UnknownLocalityXYZ").data)
        self.assertIn(b"Shantilal Shah Engineering College", self.client.get("/explore-area?area=Sidsar").data)
        self.client.post("/login", data={"email":"admin@example.test", "password":"test-admin-password"})
        self.client.post("/admin/area-content?kind=area", data={
            "name":"Test locality", "aliases":"Test landmark", "source":"https://example.test/area",
            "latitude":"21.75", "longitude":"72.14", "coordinate_source":"https://example.test/map",
            "precision_note":"Reference point", "verified":"yes"})
        self.client.post("/admin/area-content?kind=service", data={
            "name":"Test reading room", "area":"Test locality", "category":"Library",
            "source":"https://example.test/service", "latitude":"21.751", "longitude":"72.14",
            "coordinate_source":"https://example.test/map", "verified":"yes"})
        page=self.client.get("/explore-area?area=Test+landmark&category=service&sort=distance")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Test reading room", page.data)
        self.assertIn(b"straight line", page.data)
        self.assertIn(b"area-map-data", page.data)
        with hub.app.app_context():
            db=hub.get_db()
            service_id=db.execute("SELECT id FROM facilities WHERE name='Test reading room'").fetchone()[0]
            hub.init_db()
            self.assertIsNotNone(db.execute("SELECT id FROM facilities WHERE id=?", (service_id,)).fetchone())
        self.client.post("/admin/area-content", query_string={"kind":"service","id":service_id},
                         data={"action":"deactivate"})
        self.assertNotIn(b"Test reading room", self.client.get("/explore-area?area=Test+locality").data)
        self.assertEqual(self.client.get("/explore-area?area=Sidsar&lang=gu").status_code, 200)
        course_url=f"/admin/area-courses/{self.college_id}"
        self.assertEqual(self.client.get(course_url).status_code,200)
        self.client.post(course_url,data={"name":"Test course","fee":"Not provided"})
        with hub.app.app_context():
            course_id=hub.get_db().execute("SELECT id FROM courses WHERE college_id=? AND name=?",
                                           (self.college_id,"Test course")).fetchone()[0]
        self.client.post(course_url,data={"course_id":course_id,"name":"Updated test course"})
        self.assertIn(b"Updated test course",self.client.get(course_url).data)
        self.client.post(course_url,data={"course_id":course_id,"action":"remove"})
        self.assertNotIn(b"Updated test course",self.client.get(course_url).data)

    def test_correction_prefill_and_admin_contact_handling(self):
        correction=self.client.get("/report",query_string={"kind":"correction","name":"Test Hostel"})
        self.assertIn(b'value="Test Hostel"',correction.data)
        self.client.post("/contact",data={"name":"Student","message":"Please check this detail"})
        self.assertEqual(self.client.post("/admin/contact/1/status",data={"status":"handled"}).status_code,403)
        self.client.post("/login",data={"email":"admin@example.test","password":"test-admin-password"})
        admin_page=self.client.get("/admin")
        self.assertIn(b"Mark handled",admin_page.data)
        self.assertEqual(self.client.post("/admin/contact/1/status",data={"status":"handled"}).status_code,302)
        with hub.app.app_context():
            status=hub.get_db().execute("SELECT status FROM contacts WHERE id=1").fetchone()[0]
        self.assertEqual(status,"handled")

    def test_official_hostel_gallery_and_details_render(self):
        with hub.app.app_context():
            db=hub.get_db()
            snk_id=db.execute("SELECT id FROM hostels WHERE name=?",("SNK Girls' College Hostel",)).fetchone()[0]
            gmiu_id=db.execute("SELECT id FROM hostels WHERE name='Gyanmanjari Innovative University hostels'").fetchone()[0]
        snk=self.client.get(f"/hostels/{snk_id}")
        self.assertIn(b"654DD8043F23B.jpg",snk.data)
        self.assertIn(b"three hostel buildings",snk.data.lower())
        gmiu=self.client.get(f"/hostels/{gmiu_id}")
        self.assertIn(b"ggc.gmiu.edu.in/img/hostel1.jpg",gmiu.data)
        self.assertIn("5–6 students".encode(),gmiu.data)

    def test_bhavnagar_transport_and_gujarat_scholarship_details(self):
        transport=self.client.get("/transport")
        self.assertIn(b"Bhavnagar transport",transport.data)
        self.assertIn("BMC City Bus — Route 8".encode(),transport.data)
        self.assertIn(b"Shantilal Shah College",transport.data)
        self.assertIn(b"0278-2424147",transport.data)
        scholarships=self.client.get("/scholarships")
        self.assertIn(b"Mukhyamantri Yuva Swavalamban Yojana",scholarships.data)
        self.assertIn(b"GOI Post Matric Scholarship for SC Students",scholarships.data)
        self.assertIn("₹6 lakh".encode(),scholarships.data)
        self.assertIn(b"scheme rules",scholarships.data.lower())

    def test_compare_data_and_moderated_review_display(self):
        with hub.app.app_context():
            college_ids=[str(row[0]) for row in hub.get_db().execute("SELECT id FROM colleges ORDER BY id LIMIT 2")]
        api=self.client.get("/api/compare",query_string={"kind":"college","ids":','.join(college_ids)})
        self.assertEqual(api.status_code,200)
        self.assertEqual(len(api.json["items"]),2)
        self.assertIn("Courses",api.json["items"][0])
        self.assertIn("Course entry & fees",api.json["items"][0])
        reversed_api=self.client.get("/api/compare",query_string={"kind":"college","ids":','.join(reversed(college_ids))})
        self.assertEqual(reversed_api.json["items"][0]["name"],api.json["items"][1]["name"])
        self.assertEqual(self.client.get("/api/compare?kind=invalid&ids=1,2").status_code,400)

    def test_commute_finder_does_not_invent_routes(self):
        response=self.client.get("/commute",query_string={"college":self.college_id,"hostel":self.hostel_id})
        self.assertEqual(response.status_code,200)
        self.assertIn(b"No direct route record is available",response.data)
        self.assertIn(b"Open addresses in Google Maps",response.data)

    def test_student_registration_favourite_review_and_submissions(self):
        response = self.client.post("/register", data={"name":"Student One", "email":"student@example.test", "password":"safe-student-password"}, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Hello, Student One", response.data)
        self.client.post(f"/favourite/college/{self.college_id}", follow_redirects=True)
        self.assertIn(b"Maharaja Krishnakumarsinhji", self.client.get("/dashboard").data)
        self.client.post(f"/favourite/college/{self.college_id}/remove", follow_redirects=True)
        self.assertNotIn(b"Maharaja Krishnakumarsinhji", self.client.get("/dashboard").data)
        self.client.post(f"/reviews/college/{self.college_id}", data={"rating":"5", "body":"Helpful campus information"}, follow_redirects=True)
        self.assertIn(b"Pending", self.client.get("/dashboard").data)
        self.client.post("/report", data={"kind":"college", "name":"New local college", "details":"Please review this official listing"}, follow_redirects=True)
        self.assertIn(b"New local college", self.client.get("/dashboard").data)
        self.client.post("/contact", data={"name":"Student One", "method":"student@example.test", "subject":"Question", "message":"Please share more details."}, follow_redirects=True)
        self.client.post("/preferences/reminders", data={"scholarship_reminders":"on"}, follow_redirects=True)
        with hub.app.app_context():
            db=hub.get_db()
            self.assertEqual(db.execute("SELECT COUNT(*) FROM contacts").fetchone()[0],1)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM reviews WHERE status='pending'").fetchone()[0],1)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM submissions WHERE status='pending'").fetchone()[0],1)
            prefs=db.execute("SELECT scholarship_reminders,listing_updates FROM user_preferences").fetchone()
            self.assertEqual(tuple(prefs),(1,0))

    def test_referral_tracking_and_admin_reward_controls(self):
        self.client.post("/register", data={"name":"Inviter", "email":"inviter@example.test", "password":"safe-student-password"})
        self.assertEqual(self.client.get("/referrals").status_code,200)
        with hub.app.app_context():
            code=hub.get_db().execute("SELECT referral_code FROM users WHERE email='inviter@example.test'").fetchone()[0]
        self.client.post("/logout")
        self.client.post("/register", data={"name":"Invitee", "email":"invitee@example.test", "password":"safe-student-password", "referral_code":code})
        with hub.app.app_context():
            db=hub.get_db()
            referral=db.execute("SELECT * FROM referrals").fetchone()
            self.assertEqual(referral["status"],"pending")
            self.assertEqual(referral["code"],code)
        self.client.post("/logout")
        self.client.post("/login", data={"email":"admin@example.test", "password":"test-admin-password"})
        # Reward approval is blocked until the admin configures public reward details.
        response=self.client.post(f"/admin/referrals/{referral['id']}/status",data={"status":"reward_approved"},follow_redirects=True)
        self.assertIn(b"Configure and publish a reward",response.data)
        self.client.post("/admin/referrals/config",data={"reward_type":"Book voucher","reward_value":"After eligibility review"})
        self.client.post(f"/admin/referrals/{referral['id']}/status",data={"status":"qualified"})
        with hub.app.app_context():
            self.assertEqual(hub.get_db().execute("SELECT status FROM referrals WHERE id=?",(referral["id"],)).fetchone()[0],"qualified")

    def test_admin_protection_listing_and_moderation(self):
        self.assertEqual(self.client.get("/admin").status_code, 403)
        self.client.post("/report", data={"kind":"hostel", "name":"Test hostel", "details":"Check details"})
        self.client.post("/register", data={"name":"Student Two", "email":"student2@example.test", "password":"safe-student-password"})
        self.client.post(f"/reviews/hostel/{self.hostel_id}", data={"rating":"4", "body":"Useful listing"})
        self.client.post("/logout")
        self.client.post("/login", data={"email":"admin@example.test", "password":"test-admin-password"})
        self.assertEqual(self.client.get("/admin").status_code, 200)
        response=self.client.post("/admin/listing/new", data={"kind":"college", "name":"Test College", "area":"Mahuva", "source":"https://example.test"}, follow_redirects=True)
        self.assertIn(b"Test College", response.data)
        with hub.app.app_context():
            db=hub.get_db()
            new_id=db.execute("SELECT id FROM colleges WHERE name='Test College'").fetchone()[0]
            submission_id=db.execute("SELECT id FROM submissions WHERE name='Test hostel'").fetchone()[0]
            review_id=db.execute("SELECT id FROM reviews WHERE body='Useful listing'").fetchone()[0]
        self.client.post(f"/admin/listing/colleges/{new_id}", data={"status":"approved", "verify":"yes"})
        self.client.post(f"/admin/moderate/submissions/{submission_id}", data={"status":"approved"})
        self.client.post(f"/admin/moderate/reviews/{review_id}", data={"status":"approved"})
        with hub.app.app_context():
            db=hub.get_db()
            self.assertIsNotNone(db.execute("SELECT verified_at FROM colleges WHERE id=?",(new_id,)).fetchone()[0])
            self.assertEqual(db.execute("SELECT status FROM submissions WHERE id=?",(submission_id,)).fetchone()[0],"approved")
            self.assertEqual(db.execute("SELECT status FROM reviews WHERE id=?",(review_id,)).fetchone()[0],"approved")
        self.assertIn(b"Student reviews",self.client.get(f"/hostels/{self.hostel_id}").data)

    def test_post_only_actions_and_error_pages(self):
        self.assertEqual(self.client.get("/logout").status_code, 405)
        self.assertEqual(self.client.get("/does-not-exist").status_code, 404)
        response=self.client.get("/", query_string={"lang":"gu"})
        self.assertIn(b'<html lang="gu">', response.data)


if __name__ == "__main__":
    unittest.main()
