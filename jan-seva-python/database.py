import sqlite3
import os
import json
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'janseva.db')

# Uniform passcode for all department logins as requested
UNIFORM_DEPT_PASSCODE = "dept123"

CITIES = ["Durg - Bhilai", "Raipur", "Bilaspur"]

# Verified office locations & details for Durg-Bhilai, Raipur, and Bilaspur
DEPARTMENT_OFFICES = [
    # 1. Public Works Dept (PWD)
    {
        "office_id": "pwd_durg_civil",
        "department": "Public Works Dept (PWD)",
        "city": "Durg - Bhilai",
        "area": "Durg - Civil Lines",
        "office_name": "PWD Division Office - Durg",
        "address": "PWD Sub-Division / Division Office, Civil Lines, Durg, Chhattisgarh - 491001",
        "contact": "Durg Division Office",
        "email": "collector-drg.cg@gov.in",
    },
    {
        "office_id": "pwd_bhilai_powerhouse",
        "department": "Public Works Dept (PWD)",
        "city": "Durg - Bhilai",
        "area": "Bhilai - Power House & Sector 5",
        "office_name": "PWD Office - Bhilai (Power House / Sector 5)",
        "address": "PWD Campus, Near Bus Stand, Power House (Sub-office: Sector 5), Bhilai, Chhattisgarh - 490001",
        "contact": "Bhilai Sub-Division",
        "email": "mail@bhilainagarnigam.com",
    },
    {
        "office_id": "pwd_raipur_navaraipur",
        "department": "Public Works Dept (PWD)",
        "city": "Raipur",
        "area": "Raipur - Nava Raipur & Civil Lines",
        "office_name": "PWD Head Office - Raipur",
        "address": "Nirman Bhawan, North Block, Sector-19, Nava Raipur, Atal Nagar (Local: Sirpur Bhavan, Civil Lines), Raipur, CG - 492002",
        "contact": "Nidaan 1100",
        "email": "nigam.raipur.cg@nic.in",
    },
    {
        "office_id": "pwd_bilaspur_mangla",
        "department": "Public Works Dept (PWD)",
        "city": "Bilaspur",
        "area": "Bilaspur - District Court / Mangla",
        "office_name": "PWD Zonal & Division Office - Bilaspur",
        "address": "Chief Engineer / Zonal & Division Offices, Near District Court Area / Mangla, Bilaspur, Chhattisgarh - 495001",
        "contact": "Nidaan 1100",
        "email": "collector-bsp.cg@gov.in",
    },

    # 2. Water Supply & Sewerage Board (PHED & Municipal Water Works)
    {
        "office_id": "water_durg_rajendra",
        "department": "Water Supply & Sewerage Board",
        "city": "Durg - Bhilai",
        "area": "Durg - Rajendra Park & Gaurav Path",
        "office_name": "PHED & Water Works - Durg",
        "address": "Executive Engineer PHED Division, Near Rajendra Park, Durg - 491001 & Nagar Nigam Durg, Gaurav Path, Durg",
        "contact": "+91-788-2322148",
        "email": "durgmc@gmail.com",
    },
    {
        "office_id": "water_bhilai_supela",
        "department": "Water Supply & Sewerage Board",
        "city": "Durg - Bhilai",
        "area": "Bhilai - Supela, Nehru Nagar & Vaishali Nagar",
        "office_name": "Water Works Dept - Bhilai Nagar Nigam",
        "address": "Bhilai Municipal Corporation Water Works, G.E. Road, Supela, Bhilai, District Durg, CG - 490023",
        "contact": "+91-788-2295055",
        "email": "mail@bhilainagarnigam.com",
    },
    {
        "office_id": "water_raipur_indravati",
        "department": "Water Supply & Sewerage Board",
        "city": "Raipur",
        "area": "Raipur - Nava Raipur & Gandhi Udyan",
        "office_name": "PHED & Water Dept - Raipur",
        "address": "PHED HQ Indravati Bhawan Block-3, Nava Raipur (492002) & Nagar Nigam Raipur, Near Gandhi Udyan, Raipur",
        "contact": "+91-771-2535780 / 1100",
        "email": "nigam.raipur.cg@nic.in",
    },
    {
        "office_id": "water_bilaspur_kududand",
        "department": "Water Supply & Sewerage Board",
        "city": "Bilaspur",
        "area": "Bilaspur - Kududand & Nehru Chowk",
        "office_name": "PHED & Water Works - Bilaspur",
        "address": "Executive Engineer PHED Division, Kududand Pani Tanki (495001) & Vikas Bhawan, Nehru Chowk, Bilaspur",
        "contact": "+91-7752-222642",
        "email": "commissionerbmcbilaspur@gmail.com",
    },

    # 3. Drainage Maintenance Dept (Municipal Corporation Zones)
    {
        "office_id": "drain_durg_gauravpath",
        "department": "Drainage Maintenance Dept",
        "city": "Durg - Bhilai",
        "area": "Durg - Gaurav Path",
        "office_name": "Drainage Maintenance - Nagar Nigam Durg",
        "address": "Durg Municipal Corporation, In front of Labour Court, Gaurav Path, Durg, Chhattisgarh - 490006",
        "contact": "+91-788-2322148",
        "email": "durgmc2017@gmail.com",
    },
    {
        "office_id": "drain_bhilai_zones",
        "department": "Drainage Maintenance Dept",
        "city": "Durg - Bhilai",
        "area": "Bhilai - Zones 1-5 (Nehru Nagar, Vaishali Nagar, Sector 6)",
        "office_name": "Drainage Maintenance - Bhilai Zones 1-5",
        "address": "Nagar Nigam Bhilai HQ, G.E. Road, Supela (Zones: Nehru Nagar, Vaishali Nagar, Mother Teresa Nagar, Shivaji Nagar, Sector 6), Bhilai - 490023",
        "contact": "+91-788-2295055",
        "email": "nigam_bhilai@yahoo.co.in",
    },
    {
        "office_id": "drain_raipur_zones",
        "department": "Drainage Maintenance Dept",
        "city": "Raipur",
        "area": "Raipur - Zones 1-10 (Khamtarai, Fafadih, Shankar Nagar, Bhatagaon)",
        "office_name": "Drainage Maintenance - Raipur Nagar Nigam",
        "address": "White House Building, Gandhi Udyan, Azad Chowk Road (Zones 1-10: Khamtarai, Fafadih, Shankar Nagar, Malviya Road, Bhatagaon, Mahoba Bazar, Mowa, Amlidih), Raipur - 492001",
        "contact": "+91-771-2535780 / +91-771-2535790",
        "email": "admin@mcraipur.in",
    },
    {
        "office_id": "drain_bilaspur_zones",
        "department": "Drainage Maintenance Dept",
        "city": "Bilaspur",
        "area": "Bilaspur - Zones 1-8 (Sakri, Tifra, Vyapar Vihar, Torwa)",
        "office_name": "Drainage Maintenance - Bilaspur Nagar Nigam",
        "address": "Vikas Bhawan, Nehru Chowk (Zones 1-8: Sakri, Tifra, Town Hall, Vyapar Vihar, Rajkishor Nagar, Torwa, City Bus Depot), Bilaspur - 495001",
        "contact": "+91-7752-222642",
        "email": "commissionerbmcbilaspur@gmail.com",
    },

    # 4. Municipal Sanitation & Solid Waste Management
    {
        "office_id": "sanitation_durg_gauravpath",
        "department": "Municipal Sanitation & Solid Waste Management",
        "city": "Durg - Bhilai",
        "area": "Durg - Gaurav Path",
        "office_name": "Sanitation & Solid Waste - Nagar Nigam Durg",
        "address": "In front of Labour Court, Gaurav Path, Durg, Chhattisgarh - 490006",
        "contact": "+91-788-2322148",
        "email": "durgmc@gmail.com",
    },
    {
        "office_id": "sanitation_bhilai_supela",
        "department": "Municipal Sanitation & Solid Waste Management",
        "city": "Durg - Bhilai",
        "area": "Bhilai - Supela & Zones 1-5",
        "office_name": "Health & Sanitation - Nagar Nigam Bhilai",
        "address": "G.E. Road, Supela, Bhilai, District Durg, Chhattisgarh - 490023",
        "contact": "+91-788-2295055",
        "email": "mail@bhilainagarnigam.com",
    },
    {
        "office_id": "sanitation_raipur_gandhiudyan",
        "department": "Municipal Sanitation & Solid Waste Management",
        "city": "Raipur",
        "area": "Raipur - Gandhi Udyan & Zones 1-10",
        "office_name": "Sanitation Wing - Nagar Nigam Raipur",
        "address": "Main Office, Near Women's Police Station, Gandhi Udyan, Raipur, Chhattisgarh - 492001",
        "contact": "+91-771-2535780 / 1100",
        "email": "nigam.raipur.cg@nic.in",
    },
    {
        "office_id": "sanitation_bilaspur_nehruchowk",
        "department": "Municipal Sanitation & Solid Waste Management",
        "city": "Bilaspur",
        "area": "Bilaspur - Nehru Chowk (Vikas Bhawan)",
        "office_name": "Sanitation & Solid Waste - Bilaspur Nagar Nigam",
        "address": "Vikas Bhawan, Nehru Chowk, Bilaspur, Chhattisgarh - 495001",
        "contact": "+91-7752-222642",
        "email": "commissionerbmcbilaspur@gmail.com",
    },

    # 5. Electrical Infrastructure Dept (CSPDCL & Street Light Cells)
    {
        "office_id": "electric_bhilai_powerhouse",
        "department": "Electrical Infrastructure Dept",
        "city": "Durg - Bhilai",
        "area": "Bhilai & Durg - Power House, Supela, Vaishali Nagar",
        "office_name": "CSPDCL Zonal Office - Durg / Bhilai",
        "address": "Power House Area, Bhilai Town Zone Office (Sub-zones: Supela DC, Vaishali Nagar, Kohka, Bhilai-3), Durg, CG",
        "contact": "1912 / 0788-2225886 / 0788-295809",
        "email": "customercare1912@cspc.co.in",
    },
    {
        "office_id": "electric_raipur_danganiya",
        "department": "Electrical Infrastructure Dept",
        "city": "Raipur",
        "area": "Raipur - Danganiya (Vidyut Sewa Bhavan)",
        "office_name": "CSPDCL Head Office - Raipur",
        "address": "Chhattisgarh State Power Distribution Co. Ltd. (CSPDCL), Vidyut Sewa Bhavan, Danganiya, Raipur, CG - 492013",
        "contact": "1912 / 1800-233-4687",
        "email": "cspdcl@cspc.co.in",
    },
    {
        "office_id": "electric_bilaspur_tifra",
        "department": "Electrical Infrastructure Dept",
        "city": "Bilaspur",
        "area": "Bilaspur - Tifra",
        "office_name": "CSPDCL Regional Office - Bilaspur",
        "address": "Old Vidyut Mandal Colony, Tifra, Bilaspur, Chhattisgarh - 495223",
        "contact": "1912 / 1800-233-4687",
        "email": "customercare1912@cspc.co.in",
    },

    # 6. Town Planning & Enforcement Dept (TCP & Municipal Enforcement)
    {
        "office_id": "enforcement_durg_mahaveernagar",
        "department": "Town Planning & Enforcement Dept",
        "city": "Durg - Bhilai",
        "area": "Durg - Mahaveer Nagar (Behind Collectorate)",
        "office_name": "Town & Country Planning - Durg / Bhilai",
        "address": "Behind Collectorate Parisar, Mahaveer Nagar, Balak Bhawan Path, Durg, Chhattisgarh",
        "contact": "0788-2322655",
        "email": "collector-drg.cg@gov.in",
    },
    {
        "office_id": "enforcement_raipur_shastrichowk",
        "department": "Town Planning & Enforcement Dept",
        "city": "Raipur",
        "area": "Raipur - Shastri Chowk & Nava Raipur",
        "office_name": "Town & Country Planning - Raipur",
        "address": "R.D.A. Bhawan, Shastri Chowk (Directorate: Indravati Bhawan Block-4, Nava Raipur - 492002), Raipur, CG",
        "contact": "0771-2426024",
        "email": "collector-rpr.cg@gov.in",
    },
    {
        "office_id": "enforcement_bilaspur_collectorate",
        "department": "Town Planning & Enforcement Dept",
        "city": "Bilaspur",
        "area": "Bilaspur - Collectorate Campus",
        "office_name": "Town & Country Planning - Bilaspur",
        "address": "New Composite Building, Collectorate Campus, Bilaspur, Chhattisgarh - 495001",
        "contact": "07752-223344",
        "email": "collector-bsp.cg@gov.in",
    },

    # 7. General Civic Grievance Cell (Collectorate Jan Shikayat / Nidaan 1100)
    {
        "office_id": "grievance_durg_collectorate",
        "department": "General Civic Grievance Cell",
        "city": "Durg - Bhilai",
        "area": "Durg - Kachahari Road (Collectorate)",
        "office_name": "Jan Shikayat Cell - Durg Collectorate",
        "address": "Collectorate Building, Kachahari Road, Durg, Chhattisgarh - 491001",
        "contact": "0788-2322655 / 1100",
        "email": "collector-drg.cg@gov.in",
    },
    {
        "office_id": "grievance_raipur_kutchery",
        "department": "General Civic Grievance Cell",
        "city": "Raipur",
        "area": "Raipur - Kutchery Chowk (Collectorate)",
        "office_name": "Jan Shikayat Cell - Raipur Collectorate",
        "address": "Collectorate, Kutchery Chowk, Raipur, Chhattisgarh - 492001",
        "contact": "0771-2426024 / 1100",
        "email": "collector-rpr.cg@gov.in",
    },
    {
        "office_id": "grievance_bilaspur_civillines",
        "department": "General Civic Grievance Cell",
        "city": "Bilaspur",
        "area": "Bilaspur - Civil Lines / Mungeli Naka",
        "office_name": "Jan Shikayat Cell - Bilaspur Collectorate",
        "address": "Collectorate Building Campus, Civil Lines / Mungeli Naka, Bilaspur, Chhattisgarh - 495001",
        "contact": "07752-223344 / 1100",
        "email": "collector-bsp.cg@gov.in",
    },
]

CATEGORY_TO_DEPT = {
    "Road & Potholes": "Public Works Dept (PWD)",
    "Drinking Water": "Water Supply & Sewerage Board",
    "Drain & Gutter": "Drainage Maintenance Dept",
    "Sanitation": "Municipal Sanitation & Solid Waste Management",
    "Street Light": "Electrical Infrastructure Dept",
    "Encroachment": "Town Planning & Enforcement Dept",
    "Other": "General Civic Grievance Cell",
}


def get_db_connection():
    conn = sqlite3.connect(DB_PATH, timeout=20.0)
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_column(cursor, table, column, definition):
    cursor.execute(f"PRAGMA table_info({table})")
    existing = {row["name"] for row in cursor.fetchall()}
    if column not in existing:
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def infer_area_and_office(department, address=""):
    """Selects the matching registered office for Durg-Bhilai, Raipur, or Bilaspur."""
    addr_lower = (address or "").lower()
    dept_offices = [o for o in DEPARTMENT_OFFICES if o["department"] == department]
    if not dept_offices:
        dept_offices = [o for o in DEPARTMENT_OFFICES if o["office_id"] == "grievance_durg_collectorate"]

    # Match specific sub-location first, then city
    location_hints = [
        ("bhilai", "Bhilai"),
        ("supela", "Bhilai"),
        ("power house", "Bhilai"),
        ("vaishali nagar", "Bhilai"),
        ("nehru nagar", "Bhilai"),
        ("sector 5", "Bhilai"),
        ("sector 6", "Bhilai"),
        ("durg", "Durg"),
        ("gaurav path", "Durg"),
        ("rajendra park", "Durg"),
        ("raipur", "Raipur"),
        ("nava raipur", "Raipur"),
        ("danganiya", "Raipur"),
        ("shankar nagar", "Raipur"),
        ("fafadih", "Raipur"),
        ("bhatagaon", "Raipur"),
        ("bilaspur", "Bilaspur"),
        ("tifra", "Bilaspur"),
        ("kududand", "Bilaspur"),
        ("mangla", "Bilaspur"),
        ("nehru chowk", "Bilaspur"),
        ("vyapar vihar", "Bilaspur"),
    ]

    matched_token = None
    for kw, token in location_hints:
        if kw in addr_lower:
            matched_token = token
            break

    if matched_token:
        # Prefer exact area match (e.g. Bhilai vs Durg) before city match
        for o in dept_offices:
            if matched_token.lower() in o["area"].lower():
                return o["office_id"], f"{o['city']} ({o['area']})"
        for o in dept_offices:
            if matched_token.lower() in o["city"].lower():
                return o["office_id"], f"{o['city']} ({o['area']})"

    default_office = dept_offices[0]
    return default_office["office_id"], f"{default_office['city']} ({default_office['area']})"


def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS complaints (
            id TEXT PRIMARY KEY,
            photo TEXT,
            photo_hash TEXT,
            description TEXT NOT NULL,
            category TEXT NOT NULL,
            category_source TEXT,
            confidence REAL,
            lat REAL,
            lng REAL,
            address TEXT,
            status TEXT NOT NULL DEFAULT 'Submitted',
            assigned_dept TEXT,
            submitted_at TEXT NOT NULL,
            status_history TEXT NOT NULL
        )
    ''')

    _ensure_column(cursor, "complaints", "citizen_name", "TEXT DEFAULT 'Citizen'")
    _ensure_column(cursor, "complaints", "citizen_mobile", "TEXT DEFAULT ''")
    _ensure_column(cursor, "complaints", "assigned_office_id", "TEXT DEFAULT ''")
    _ensure_column(cursor, "complaints", "assigned_area", "TEXT DEFAULT ''")
    _ensure_column(cursor, "complaints", "image_pred", "TEXT DEFAULT ''")
    _ensure_column(cursor, "complaints", "image_conf", "REAL DEFAULT 0.0")
    _ensure_column(cursor, "complaints", "text_pred", "TEXT DEFAULT ''")
    _ensure_column(cursor, "complaints", "text_conf", "REAL DEFAULT 0.0")
    _ensure_column(cursor, "complaints", "action_note", "TEXT DEFAULT ''")

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            mobile TEXT UNIQUE NOT NULL,
            created_at TEXT NOT NULL
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS department_offices (
            office_id TEXT PRIMARY KEY,
            department TEXT NOT NULL,
            area TEXT NOT NULL,
            office_name TEXT NOT NULL,
            password TEXT NOT NULL DEFAULT 'dept123'
        )
    ''')

    _ensure_column(cursor, "department_offices", "city", "TEXT DEFAULT 'Durg - Bhilai'")
    _ensure_column(cursor, "department_offices", "address", "TEXT DEFAULT ''")
    _ensure_column(cursor, "department_offices", "contact", "TEXT DEFAULT ''")
    _ensure_column(cursor, "department_offices", "email", "TEXT DEFAULT ''")

    # Sync latest registered offices and enforce uniform passcode across every department office
    valid_ids = [o["office_id"] for o in DEPARTMENT_OFFICES]
    placeholders = ",".join("?" for _ in valid_ids)
    cursor.execute(f"DELETE FROM department_offices WHERE office_id NOT IN ({placeholders})", valid_ids)

    for o in DEPARTMENT_OFFICES:
        cursor.execute('''
            INSERT INTO department_offices (office_id, department, city, area, office_name, address, contact, email, password)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(office_id) DO UPDATE SET
                department = excluded.department,
                city = excluded.city,
                area = excluded.area,
                office_name = excluded.office_name,
                address = excluded.address,
                contact = excluded.contact,
                email = excluded.email,
                password = excluded.password
        ''', (
            o["office_id"],
            o["department"],
            o["city"],
            o["area"],
            o["office_name"],
            o["address"],
            o["contact"],
            o["email"],
            UNIFORM_DEPT_PASSCODE,
        ))

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,
            value INTEGER
        )
    ''')

    cursor.execute('SELECT value FROM meta WHERE key = "counter"')
    if not cursor.fetchone():
        cursor.execute('INSERT INTO meta (key, value) VALUES ("counter", 0)')

    conn.commit()

    cursor.execute('SELECT COUNT(*) as count FROM complaints')
    count = cursor.fetchone()['count']

    if count == 0:
        seed_demo_data(conn)
    else:
        # Ensure existing complaints point to valid Chhattisgarh office IDs if previously using old placeholder IDs
        valid_set = set(valid_ids)
        cursor.execute('SELECT id, category, assigned_dept, address, assigned_office_id FROM complaints')
        for row in cursor.fetchall():
            if not row['assigned_office_id'] or row['assigned_office_id'] not in valid_set:
                dept = CATEGORY_TO_DEPT.get(row['category'], row['assigned_dept'] or 'General Civic Grievance Cell')
                office_id, area = infer_area_and_office(dept, row['address'])
                cursor.execute(
                    'UPDATE complaints SET assigned_dept = ?, assigned_office_id = ?, assigned_area = ? WHERE id = ?',
                    (dept, office_id, area, row['id'])
                )
        conn.commit()

    conn.close()


def generate_complaint_id(cursor):
    cursor.execute('SELECT value FROM meta WHERE key = "counter"')
    row = cursor.fetchone()
    counter = row['value'] + 1
    cursor.execute('UPDATE meta SET value = ? WHERE key = "counter"', (counter,))

    year = datetime.now().year
    return f"CMP{year}{counter:04d}"


def seed_demo_data(conn):
    cursor = conn.cursor()
    demo_complaints = [
        {
            "description": "Huge pothole on G.E. Road near Power House Bus Stand causing heavy traffic and risk of accidents.",
            "category": "Road & Potholes",
            "category_source": "nlp_model",
            "confidence": 0.95,
            "lat": 21.1938,
            "lng": 81.3509,
            "address": "Near Power House Bus Stand, Bhilai, Durg - Bhilai, CG",
            "status": "Submitted",
            "assigned_dept": "Public Works Dept (PWD)",
            "assigned_office_id": "pwd_bhilai_powerhouse",
            "assigned_area": "Durg - Bhilai (Bhilai - Power House & Sector 5)",
            "citizen_name": "Aarav Deshmukh",
            "citizen_mobile": "9876543210",
            "photo_hash": ""
        },
        {
            "description": "Drinking water pipeline leakage near Shankar Nagar water tank since morning.",
            "category": "Drinking Water",
            "category_source": "nlp_model",
            "confidence": 0.91,
            "lat": 21.2514,
            "lng": 81.6296,
            "address": "Shankar Nagar, Raipur, Chhattisgarh",
            "status": "Assigned",
            "assigned_dept": "Water Supply & Sewerage Board",
            "assigned_office_id": "water_raipur_indravati",
            "assigned_area": "Raipur (Raipur - Nava Raipur & Gandhi Udyan)",
            "citizen_name": "Priya Verma",
            "citizen_mobile": "9811223344",
            "photo_hash": ""
        },
        {
            "description": "Open drain overflowing onto Vyapar Vihar street, emitting foul sewage smell.",
            "category": "Drain & Gutter",
            "category_source": "nlp_model",
            "confidence": 0.93,
            "lat": 22.0797,
            "lng": 82.1409,
            "address": "Vyapar Vihar, Bilaspur, Chhattisgarh",
            "status": "In Progress",
            "assigned_dept": "Drainage Maintenance Dept",
            "assigned_office_id": "drain_bilaspur_zones",
            "assigned_area": "Bilaspur (Bilaspur - Zones 1-8 (Sakri, Tifra, Vyapar Vihar, Torwa))",
            "citizen_name": "Rohan Sahu",
            "citizen_mobile": "9899001122",
            "photo_hash": ""
        },
        {
            "description": "Garbage dump accumulated near Gaurav Path not cleared for 4 days.",
            "category": "Sanitation",
            "category_source": "nlp_model",
            "confidence": 0.89,
            "lat": 21.1904,
            "lng": 81.2849,
            "address": "Gaurav Path, Durg, Chhattisgarh",
            "status": "Resolved",
            "assigned_dept": "Municipal Sanitation & Solid Waste Management",
            "assigned_office_id": "sanitation_durg_gauravpath",
            "assigned_area": "Durg - Bhilai (Durg - Gaurav Path)",
            "citizen_name": "Neha Tiwari",
            "citizen_mobile": "9765432109",
            "photo_hash": ""
        },
        {
            "description": "Street light poles near Tifra main crossing are off at night, road completely dark.",
            "category": "Street Light",
            "category_source": "nlp_model",
            "confidence": 0.96,
            "lat": 22.0542,
            "lng": 82.1380,
            "address": "Tifra Crossing, Bilaspur, Chhattisgarh",
            "status": "Submitted",
            "assigned_dept": "Electrical Infrastructure Dept",
            "assigned_office_id": "electric_bilaspur_tifra",
            "assigned_area": "Bilaspur (Bilaspur - Tifra)",
            "citizen_name": "Vikram Kaushik",
            "citizen_mobile": "9988776655",
            "photo_hash": ""
        }
    ]

    for c in demo_complaints:
        cid = generate_complaint_id(cursor)
        submitted_at = datetime.now().isoformat()
        history = [
            {"status": "Submitted", "timestamp": submitted_at, "note": "Complaint registered"}
        ]
        if c["status"] != "Submitted":
            history.append({
                "status": c["status"],
                "timestamp": submitted_at,
                "note": f"Assigned to {c['assigned_dept']} ({c['assigned_area']})"
            })

        cursor.execute('''
            INSERT INTO complaints (
                id, photo, photo_hash, description, category, category_source, confidence,
                lat, lng, address, status, assigned_dept, assigned_office_id, assigned_area,
                citizen_name, citizen_mobile, submitted_at, status_history
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            cid,
            "",
            c["photo_hash"],
            c["description"],
            c["category"],
            c["category_source"],
            c["confidence"],
            c["lat"],
            c["lng"],
            c["address"],
            c["status"],
            c["assigned_dept"],
            c["assigned_office_id"],
            c["assigned_area"],
            c["citizen_name"],
            c["citizen_mobile"],
            submitted_at,
            json.dumps(history)
        ))

    conn.commit()
