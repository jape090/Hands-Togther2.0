# Hands Together — Community Support Platform

A responsive website for a Bangladesh community support platform. It includes Community Member, Volunteer, Organization, and administrator accounts; a Lost & Found board; donations and help requests; medical and community charity campaigns; volunteer opportunities; profile and activity tracking; and administrator review tools. Flask handles page routes and JSON APIs; SQLite stores submitted data locally.

## Run it with Flask

Install Python 3 first if it is not already on your computer: https://www.python.org/downloads/windows/. On Windows, the installer should make the `py` command available. Then install the Flask dependency from a terminal in this folder:

```bash
py -m pip install -r requirements.txt
```

Start the Flask development server:

```bash
py app.py
```

Then visit `http://127.0.0.1:5000`. The Flask app provides `/`, `/signup`, `/login`, `/found`, `/donate`, `/medical-fundraising`, `/charity-campaigns`, `/requests`, `/account`, `/organizations/<id>`, `/messages`, `/volunteer`, and `/admin/campaigns` routes. Port 5000 avoids conflicting with the earlier static preview server on port 8000.

On Windows, you can instead double-click `run.bat`. It installs the listed Flask dependency and starts the app.

## Project structure

```text
HandsTogether/
├── app.py                  # development entry point
├── hands_together/
│   ├── __init__.py         # application factory and configuration
│   ├── routes.py           # page and JSON API routes
│   └── models.py           # SQLite schema and database helpers
├── templates/              # Flask HTML templates
│   ├── index.html
│   ├── signup.html
│   ├── login.html
│   ├── found.html
│   ├── medical_fundraising.html
│   ├── charity_campaigns.html
│   ├── organization_profile.html
│   ├── admin_campaigns.html
│   └── volunteer.html
├── static/                 # browser assets
│   ├── styles.css
│   ├── app.js
│   ├── charity_campaigns.js
│   └── profile.js
├── instance/
│   └── hands_together.db   # local data (ignored by Git)
├── requirements.txt
└── run.bat
```

## Prototype scope

Flask serves the pages and API. SQLite creates `instance/hands_together.db` on the first run. Account passwords are stored as salted hashes. Lost and found reports and volunteer interest forms are stored in that local database. Posters may optionally share an email address or phone number publicly on Lost & Found reports; missing-person reports are saved with `pending_review` status and do not appear in public results until approved. The Lost & Found page suggests possible lost/found pairs when category, area, date (within 14 days), and descriptive words overlap. These are heuristic suggestions, not verified identifications; review both reports before contacting anyone. The site includes seeded demonstration volunteer listings as well as activities submitted by users and approved by an administrator. Google Fonts are optional; the site falls back to system fonts if they are unavailable. This is a local project prototype; use a production WSGI server, deployment secret, and reviewed privacy/moderation workflow before putting it on the public internet.

## Private messages and organizer contact

Signed-in users can privately contact the account owner of a published Lost & Found post, support request, volunteer activity, or item donation. Replies are available from `/messages`; messages are visible only to their sender and recipient, and senders are limited to 20 messages per hour. Missing-person reports and posts without an account owner cannot be privately messaged. Sign in before submitting a volunteer activity to link it to your account; older and demonstration activities without an owner cannot receive private messages. Existing optional public email and phone links on Lost & Found posts remain opt-in. When a volunteer joins an owned activity, the registration form explains that the contact information and note they enter will be sent privately to the organizer. Submitting a support offer notifies the request owner privately. These notifications do not use email or SMS.

## Volunteer accounts

Choose **Volunteer** from the Join Us account type list to create a volunteer account. Volunteers are sent to `/volunteer/profile` after signing up or signing in. Activity registrations made while signed in are saved to that profile. Community Members and Organizations are sent to `/account`, where they can edit their profile and review their own submissions. Organization names and descriptions are shown on their approved charity campaigns, and each organization has a public profile at `/organizations/<id>`.

## Charity campaigns

Community Members and Organizations can submit campaigns for food distribution, education support, disaster relief, community development, environmental activities, or other community needs. Campaigns stay private until an administrator approves them. Administrators review both charity and medical campaigns at `/admin/campaigns`. Signed-in Community Members and Organizations can record simulated contributions to approved charity campaigns; contributions are capped at the campaign goal and do not process or represent real payments.

## Administrator accounts

When `HANDS_TOGETHER_ADMIN_PASS` is set to a private environment value, the Join Us form offers an **Administrator** account type and asks for that phrase in a masked field. Administrator registration is otherwise disabled. Do not use a public or shared phrase. Administrators are sent to `/admin`, where they can review submissions, handle reports of inappropriate content, and remove reported posts.

## Volunteer activity suggestions

Anyone can suggest an activity using the form at the bottom of the Volunteer page. Suggestions are saved locally for administrator review and appear in the public activity list only after approval. Members can report published support requests or activities, and administrators can dismiss the report or remove the post. Request listings can be filtered by type and location, and show nearby volunteer opportunities where location details overlap.

## Request help

Community Members can request support on `/requests` by category: wheelchairs, clothes, books, food, educational materials, medical equipment, or general help. Requests include a location, details, and the specific items needed; requesters can also ask for money or both money and materials. Administrators review requests before publication. Other members can browse and filter published requests, submit a money or materials offer, or contact the requester privately. Material offers notify the requester in the private inbox. The page also shows clearly labeled sample requests for demonstration; they are not real needs and cannot receive offers.

## Donations and privacy

Donation forms record offers for administrator review; they do not process payments or collect payment credentials. A submission reference and current review status appear in the member account. Request progress counts administrator-reviewed money offers, not verified payments. Connect a trusted payment provider and verify its transactions before treating offers as completed donations.

## Medical fundraising

Community Members can submit medical campaigns at `/medical-fundraising` with a patient's full name, treatment and hospital information, fundraising goal, description, and optional medical document or supporting image. Campaigns remain private while pending and require patient/guardian consent for public sharing. Administrators can review the full submission and approve or reject it. Approved campaigns show only the patient's first name; the campaign details and uploaded files become public after approval. Uploads are limited to PDF, JPEG, PNG, or WebP files up to 3 MB. The page includes clearly marked fictional sample campaigns for preview; they are not real patients or requests and cannot receive contributions. The contribution control records simulated support only: it does not process payments, request credentials, or represent money received. Progress is capped at the campaign goal and must not be interpreted as verified funds.

## Donate items

Community Members can offer clothes, books, furniture, phones, computers, food, wheelchairs, medical equipment, educational materials, and other useful items from `/item-donations`. Each listing can include a quantity, condition or expiry information, pickup location, description, and optional photo. The page includes clearly marked sample listings for demonstration; they are not real offers and cannot be contacted. Administrators review real submissions before they appear publicly. Interested members can contact donors privately through the site; public listings do not expose donor contact details. After arranging a handoff, the donor can mark the listing as given, and it will appear on the Contributions page.

For food and medical equipment, include relevant expiry, safety, and condition details. Coordinate handoffs carefully and do not share passwords or payment credentials in messages.

Account details and submissions are stored in the local SQLite database. Before any public deployment, configure a strong `HANDS_TOGETHER_SECRET`, a private administrator access phrase, HTTPS, backups, and a reviewed privacy and moderation process.

Run the automated tests with `py -m unittest discover -s tests -v`.
