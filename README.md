# Bhavnagar Student Help Hub

A beginner-friendly, mobile-first student information directory built with Flask, SQLite, HTML, CSS and JavaScript. The seeded listings focus on Bhavnagar. The app is informational and does not guarantee admission, accommodation, availability, prices or service quality.

## Run locally

1. Install Python 3.10 or newer.
2. In this folder, create and activate a virtual environment: `python -m venv .venv` then `.venv\\Scripts\\Activate.ps1` (PowerShell).
3. Install dependencies: `pip install -r requirements.txt`.
4. Set a private session key before running in a shared environment: `$env:SECRET_KEY = "replace-with-a-long-random-value"`.
5. Start the site: `flask --app app run --debug`.
6. Open `http://127.0.0.1:5000`.

SQLite creates `instance/student_help_hub.sqlite3` the first time the app starts and adds sourced starter listings. To create the first administrator, stop the app and run `flask --app app create-admin`; follow the prompts. Use a unique, strong password and keep the database and secret key private. Never use Flask debug mode for a public deployment.

## Project map

- `app.py` — routes, SQLite schema, starter data, authentication, moderation and administrator actions.
- `templates/` — accessible pages and shared navigation.
- `static/style.css` and `static/theme-accessibility.css` — responsive layout, saved light/dark themes and higher-contrast text and focus colors.
- `static/app.js` — mobile menu, theme preference, estimate calculator, comparison selection and service-worker registration.
- `static/manifest.json`, `/service-worker.js` — install metadata and conservative caching for public pages/static files. Private account and admin pages are excluded.

## Included modules

Home/search, colleges and detail pages, hostels/PGs and detail pages, Bhavnagar city bus route stop lists and GSRTC contacts, college-to-hostel route lookup, Gujarat scholarship scheme guides, scholarships/deadlines, tutors, study resources, filterable local help list, cost estimate, comparison selection, account registration/login, favourites, in-app reminder preferences, pending student reviews, correction/listing suggestions, administrator moderation and listing creation/status management, referral codes and status tracking, contact form, WhatsApp links, privacy/disclaimer pages and public-page offline caching.

## Source and data notes

Starter college and hostel information is deliberately limited to public sources. Unknown details are marked “Not provided” or “Not confirmed”. The directory should be checked and updated before public launch. A “Verified” date is set only through the administrator action. The hero displays two MKBU campus photos sourced from [CollegeBatch's MKBU listing](https://www.collegebatch.com/4582-maharaja-krishnakumarsinhji-bhavnagar-university-in-bhavnagar); review the source's permission/terms before using them in a public deployment. Referral rewards are not offered unless an administrator configures their type and details. Reminder preferences are in-app only; no email or SMS reminders are sent.

Seed records reference the official [Bhavnagar district university directory](https://bhavnagar.nic.in/public-utility/colleges-universities/), [Government Engineering College Bhavnagar](https://gecbhavnagar.ac.in/aboutcollege/aboutcollege), [Government Medical College Bhavnagar](https://www.gmcbhavnagar.edu.in/), [GMC hostel layout](https://www.gmcbhavnagar.edu.in/hostel-layout.php), the [Gujarat government hostel directory](https://sje.gujarat.gov.in/ddcw/Government-Hostels?lang=English), [SNK hostel information](https://snkkv.com/detail/page/38/hostel), and [Samaldas Arts College](https://www.samaldasartscollege.org/). Source links appear with the listings.

College and hostel detail pages also use current public information from [MKBU courses and hostel forms](https://www.mkbhavuni.edu.in/mkbhavuniweb/courses.php), [GEC admission and hostel notices](https://gecbhavnagar.ac.in/firstyearstudents/firstyearstudents), [GMC hostel facilities and rules](https://www.gmcbhavnagar.edu.in/hostel-facility.php), [SSGEC hostel notices](https://ssgec.ac.in/Hostel.php), [Sir P. P. Institute of Science courses](https://sirppscience.edu.in/courses.php), [Gyanmanjari hostel information](https://gmiu.edu.in/gmiu/website/admission/transportation.php), [Samaldas academic programmes](https://samaldasartscollege.org/), and [Parekh Colleges programmes](https://sbpedutrust.org/programs/). Exact rent, deposits, current vacancies and several fees are not published in the cited listings, so the app marks them as unconfirmed and prompts students to contact the provider. GMC's deposit is shown with the year of the published rule and a reminder to verify the current amount.

Course records now show published durations, intake figures and 2026–27 annual tuition where the institution publishes them. The sources include the current [GMIU course catalogue](https://admission.gmiu.edu.in/courses-offered), [SSGEC course list](https://www.ssgec.ac.in/Courses.php), [Parekh Colleges programme list](https://sbpedutrust.org/programs/) and [Parekh 2026–27 fee schedule](https://www.sbpedutrust.org/fees/). Engineering applicants are directed to [Gujarat ACPC](https://gujacpc.admissions.nic.in/), and GMC applicants to the college's current admission notices. Seat counts are published capacity figures, not remaining vacancies. Parekh fee figures are annual tuition for 2026–27 and may not include every charge.

Official hostel photos are embedded from [GMC Bhavnagar](https://www.gmcbhavnagar.edu.in/hostel-facility.php), [SNK hostel](https://snkkv.com/detail/page/38/hostel) and [Gyanmanjari Girls' College](https://ggc.gmiu.edu.in/); the images load from those websites and need an internet connection. The transport page includes a general Bhavnagar street map from [OpenStreetMap](https://www.openstreetmap.org/copyright) and Google Maps direction links for orientation. They do not display live bus positions or confirm BMC / GSRTC service.

College detail pages embed official website images for MKBU, Government Medical College Bhavnagar, Shantilal Shah Engineering College, Gyanmanjari Innovative University, Sir P. P. Institute of Science and Parekh Colleges, Mahuva. GEC Bhavnagar and Samaldas Arts College have official gallery/campus-photo pages, but no direct photo file could be reliably identified during this update, so their pages link to the official college site instead of showing an unverified image. Images are loaded from the source websites and require an internet connection.

The college directory also includes Shree Swaminarayan College of Computer Science in Sardarnagar, L.R. Valia Arts and P.R. Mehta Commerce College, M. J. College of Commerce, and Smt. N.C. Gandhi & Smt. B.V. Gandhi Mahila Arts & Commerce College. Their descriptions and course summaries use each institution's official site. Direct institution-published images are shown for SSCCS, L.R. Valia and Gandhi Mahila College. Hostel detail pages include a map search for the listed address; where the address is a broad campus or area, students should confirm the exact entrance with the provider.

Bhavnagar route stop sequences are transcribed from the [BMC Green Gati route map](https://www.bmcgujarat.com/media/rgtnc2gx/routes.pdf); GSRTC station and taluka enquiry numbers come from the [GSRTC enquiry directory](https://www.gsrtc.in/site/downloads/innerPages/busEnquiry.html). The transport map uses different colored markers for college, hostel and library locations matched to named BMC stops. The Shantilal Shah College stop coordinates come from a [BMC bus-stop construction document](https://bmcgujarat.com/media/suaomu5h/bas-stop-3.pdf#page=147), and the Barton Library / nearby Haluriya Chowk points use [OpenStreetMap](https://www.openstreetmap.org/copyright) and a [Gujarat Info Ltd location schedule](https://gil.gujarat.gov.in/tendercms/TenderDocs/2023116145431371.pdf#page=59). These are place markers, not live tracking or a full path; verify walking entrances and current bus operations. Scholarship guidance links to the [MYSY portal and FAQ](https://mysy.guj.nic.in/), [Gujarat Scheduled Caste Welfare scheme pages](https://sje.gujarat.gov.in/DSCW/Educational?lang=English), and [Developing Castes Welfare scheme pages](https://sje.gujarat.gov.in/ddcw/Educational?lang=English). Check each portal for current year dates and final eligibility.

Student services and scholarship office contact details come from the [Bhavnagar District Student Corner](https://bhavnagar.nic.in/service/student-corner/), [Gujarat Developing Castes Welfare directory](https://sje.gujarat.gov.in/ddcw/information/1452?lang=english) and [Scheduled Caste Welfare contact page](https://sje.gujarat.gov.in/dscw/Contactus?lang=English). Study links are limited to official education services such as [SWAYAM](https://swayam.gov.in/), [ePathshala](https://epathshala.nic.in/), [UGC e-PG Pathshala](https://epgp.inflibnet.ac.in/), and the [National Digital Library of India](https://ndl.iitkgp.ac.in/). No local tutor profile is shown until a listing can be checked.

## Before a public launch

- Set a random `SECRET_KEY`, use HTTPS and secure deployment cookies, and serve behind a production WSGI server.
- Add login rate limits, account recovery, data retention/deletion controls and administrator change workflows for editing/removing records.
- Expand Gujarati translations across all page content and validate each page with Gujarati readers.
- The commute finder shows only exact saved transport records. Its Google Maps link passes the selected public addresses to Google Maps, whose route and travel estimates may change; the app itself does not claim a confirmed journey or time.
- BMC city-bus stop order comes from its published route map; that map does not publish live timetables or fares. Check the Green Gati app/operator before travelling. Scholarship dates are left unconfirmed unless published by the relevant portal.
- Add production monitoring, backups and a documented process for handling reports and provider consent.

## Manual acceptance checklist

- Browse, search and filter colleges; open a detail page and follow its source link.
- Browse hostels and confirm Food & Meals and Laundry appear inside the hostel detail.
- Confirm Bhavnagar city-bus stop lists are visible and current times/fare are labelled for operator confirmation.
- Confirm scholarship cards show eligibility, benefit notes, required documents, source and whether current dates are confirmed.
- Enter some, but not all, calculator values and check that blank values are not added as zero.
- Select two or three options in Compare.
- Register, sign in, save a favourite, submit a review and a correction; verify submissions remain pending.
- Create an administrator with the CLI, review a submission, add a sourced listing and deactivate a listing.
- Submit the contact form; test the prefilled WhatsApp link without sending it.
- Switch language and theme, then check the site at phone, tablet and desktop widths.
- Load the home page once, disconnect, and confirm public cached guidance works without false form-submission feedback.
# Student Area Query

Open **Explore area** in the navigation or visit `/explore-area`. Enter a locality or landmark, choose a category and sort by relevance, name or distance. Suggestions include English and Gujarati names for several localities.

Results use the existing approved college, hostel, transport and service records. A distance is shown only when the area reference point and the place both have recorded coordinates. It is a straight-line estimate. The directions link opens Google Maps for current travel options and times. Map markers require recorded coordinates and an internet connection to load the map.

In the admin dashboard, choose **Manage area content** to add, edit or deactivate areas, colleges, hostels, transport and services. Enter the source and optionally the coordinates and their source. Mark a record checked only after reviewing its source. For a college, open **Manage courses and fees** to maintain its course list. Unmapped places and unpublished details remain labelled as unavailable.

