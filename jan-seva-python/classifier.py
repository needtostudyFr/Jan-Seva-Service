import re
import os
import io
import base64
import pickle
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, VotingClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from database import CATEGORY_TO_DEPT

MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
MODEL_CACHE_PATH = os.path.join(MODEL_DIR, "trained_civic_models_v3.pkl")

CATEGORIES = [
    "Road & Potholes",
    "Drinking Water",
    "Drain & Gutter",
    "Sanitation",
    "Street Light",
    "Encroachment",
]

# Rich domain keyword lexicons (phrases carry stronger priority than single words)
KEYWORD_LEXICON = {
    "Road & Potholes": [
        "broken road", "damaged road", "road pothole", "big pothole", "deep pothole",
        "street damage", "speed breaker", "uneven road", "caved in", "road repair",
        "road surface", "collapsed road", "road crack", "road broken", "accident prone road",
        "pothole", "potholes", "road", "crack", "cracks", "asphalt", "highway",
        "pavement", "tar", "pit", "pits", "crater", "gaddha", "sadak", "tarmac"
    ],
    "Drinking Water": [
        "drinking water", "tap water", "water supply", "water pipeline", "water pipe",
        "pipe burst", "water leakage", "leaking pipe", "pipe leaking", "dirty tap water",
        "contaminated water", "muddy water", "no water", "water shortage", "low water pressure",
        "foul water", "water tanker", "overhead tank", "potable water", "water valve",
        "water", "drinking", "tap", "pipeline", "borewell", "tanker", "pani", "jal",
        "chlorine", "handpump", "saline"
    ],
    "Drain & Gutter": [
        "gutter water", "drain water", "sewer water", "dirty drain", "blocked drain",
        "open drain", "choked drain", "overflowing drain", "overflowing gutter",
        "manhole overflow", "open manhole", "broken manhole", "stagnant water",
        "water logging", "waterlogging", "sewer line", "storm drain", "drain cover",
        "sewage overflow", "drain blocked", "gutter blocked", "sewage water",
        "drain", "gutter", "sewage", "clogged", "overflow", "overflowing",
        "nala", "nalla", "sewer", "drainage", "sludge", "sewerage", "culvert",
        "sullage", "backflow", "manhole"
    ],
    "Sanitation": [
        "garbage dump", "garbage pile", "trash pile", "waste heap", "solid waste",
        "waste collection", "overflowing bin", "overflowing dustbin", "public toilet",
        "plastic waste", "dead animal", "garbage van", "street sweeping", "foul smell",
        "mosquito breeding", "garbage", "waste", "dump", "trash", "litter",
        "sanitation", "dustbin", "rubbish", "unhygienic", "cleaning", "stink",
        "filth", "kachra", "kuda", "sweeping", "sweeper"
    ],
    "Street Light": [
        "street light", "streetlight", "lamp post", "electric pole", "light pole",
        "broken light", "no light", "flickering light", "unlit street", "fused bulb",
        "pole light", "street lamp", "loose wire", "short circuit", "night safety",
        "light", "lamp", "outage", "dark", "darkness", "bulb", "flickering",
        "bijli", "sparking", "transformer", "blackout", "illumination"
    ],
    "Encroachment": [
        "illegal construction", "illegal shop", "illegal stall", "illegal parking",
        "illegal ramp", "roadside stall", "roadside vendor", "blocked footpath",
        "public land", "tin shed", "illegal kabza", "unauthorized construction",
        "unauthorized vendor", "blocking footpath", "blocking road",
        "encroachment", "encroach", "illegal", "unauthorized", "footpath",
        "hawker", "vendor", "occupied", "obstruction", "sidewalk", "stall",
        "thela", "kabza", "ramp"
    ],
}

# Disambiguation rules for phrases that otherwise share generic tokens like "water" or "road"
PHRASE_PRIORITY_MAP = {
    "gutter water": "Drain & Gutter",
    "drain water": "Drain & Gutter",
    "sewer water": "Drain & Gutter",
    "sewage water": "Drain & Gutter",
    "stagnant water": "Drain & Gutter",
    "water logging": "Drain & Gutter",
    "waterlogging": "Drain & Gutter",
    "open manhole": "Drain & Gutter",
    "manhole overflow": "Drain & Gutter",
    "overflowing manhole": "Drain & Gutter",
    "drinking water": "Drinking Water",
    "tap water": "Drinking Water",
    "water supply": "Drinking Water",
    "water pipe": "Drinking Water",
    "pipe burst": "Drinking Water",
    "pipe leaking": "Drinking Water",
    "no water": "Drinking Water",
    "street light": "Street Light",
    "pole light": "Street Light",
    "lamp post": "Street Light",
    "broken road": "Road & Potholes",
    "road pothole": "Road & Potholes",
    "garbage dump": "Sanitation",
    "trash pile": "Sanitation",
    "illegal shop": "Encroachment",
    "roadside vendor": "Encroachment",
    "illegal ramp": "Encroachment",
}

NLP_TRAINING_DATA = [
    # Road & Potholes
    ("Huge pothole on the main road causing traffic jams and vehicle damage", "Road & Potholes"),
    ("Broken asphalt and deep pits near the school intersection", "Road & Potholes"),
    ("Main road surface completely damaged after heavy rains", "Road & Potholes"),
    ("Dangerous crater in the middle of sector 14 road", "Road & Potholes"),
    ("Tar layer peeled off and gravel scattered across the street", "Road & Potholes"),
    ("Multiple potholes on highway link road causing bike accidents", "Road & Potholes"),
    ("Road caved in near metro pillar creating huge traffic bottleneck", "Road & Potholes"),
    ("Unrepaired road cracks and deep gaddha outside market gate", "Road & Potholes"),
    ("Broken speed breaker and damaged pavement hurting commuters", "Road & Potholes"),
    ("Sadak toot gayi hai aur bade gaddhe ho gaye hain", "Road & Potholes"),
    ("Severe road damage after underground cable digging not resurfaced", "Road & Potholes"),
    ("Road has a big pothole near the bus stop", "Road & Potholes"),
    ("Broken road in my street needs urgent asphalt patching", "Road & Potholes"),
    ("Pavement tiles uprooted and road full of deep holes", "Road & Potholes"),
    ("Asphalt crumbling on residential lane needs urgent resurfacing", "Road & Potholes"),
    ("Large pit on crossroad filled with mud making driving unsafe", "Road & Potholes"),
    ("Damaged bridge approach road with exposed iron rods and cracks", "Road & Potholes"),
    ("Uneven tarmac and deep wheel ruts on bus stand road", "Road & Potholes"),
    ("Pothole filled stretch near hospital entrance needs patching", "Road & Potholes"),
    ("Newly laid road broke within two weeks with big potholes", "Road & Potholes"),
    ("Crumbling concrete road edge breaking down along residential block", "Road & Potholes"),
    ("Deep pothole causing car suspension damage and two wheeler skids", "Road & Potholes"),

    # Drinking Water
    ("Drinking water pipeline burst wasting thousands of liters daily", "Drinking Water"),
    ("Contaminated yellow muddy water coming from household taps", "Drinking Water"),
    ("No drinking water supply in block B for the last three days", "Drinking Water"),
    ("Main water supply line leaking heavily near central market", "Drinking Water"),
    ("Foul smelling tap water unfit for drinking causing illness", "Drinking Water"),
    ("Extremely low water pressure in morning supply hours", "Drinking Water"),
    ("Public handpump broken and borewell motor not working", "Drinking Water"),
    ("Broken drinking water pipe mixing dirt into supply line", "Drinking Water"),
    ("Urgent water tanker needed as municipal water supply stopped", "Drinking Water"),
    ("Pani ki pipeline phat gayi hai aur ganda pani aa raha hai", "Drinking Water"),
    ("Leaking municipal water valve flooding street corner continuously", "Drinking Water"),
    ("Tap water tastes salty and has suspended particles", "Drinking Water"),
    ("Irregular drinking water schedule in sector 14 colony", "Drinking Water"),
    ("Water pipe is leaking on the road wasting clean water", "Drinking Water"),
    ("No water supply today in residential apartments", "Drinking Water"),
    ("Drinking water is dirty and smells bad from kitchen tap", "Drinking Water"),
    ("Overhead municipal water tank overflowing while taps stay dry", "Drinking Water"),
    ("Drinking water shortage in summer affecting entire lane", "Drinking Water"),
    ("Joint leakage in main potable water pipeline near park", "Drinking Water"),
    ("High chlorine smell and dirty sediment in drinking water supply", "Drinking Water"),
    ("Water supply pipe ruptured during road work no water in homes", "Drinking Water"),
    ("Clean drinking water pipeline broken near water booth", "Drinking Water"),

    # Drain & Gutter
    ("Open drain overflowing onto the street emitting foul sewage smell", "Drain & Gutter"),
    ("Blocked gutter and choked sewer line flooding residential alley", "Drain & Gutter"),
    ("Nala is completely clogged with silt causing severe waterlogging", "Drain & Gutter"),
    ("Open manhole with raw sewage spilling on the road", "Drain & Gutter"),
    ("Storm water drain choked before monsoon causing backflow", "Drain & Gutter"),
    ("Stagnant black sewage water standing outside houses for weeks", "Drain & Gutter"),
    ("Open gutter without slab is dangerous for children and pedestrians", "Drain & Gutter"),
    ("Sewerage line blocked causing dirty drain water to enter homes", "Drain & Gutter"),
    ("Gutter water on street spreading foul odour and mosquitoes", "Drain & Gutter"),
    ("Drain is blocked and overflowing into nearby lanes", "Drain & Gutter"),
    ("Water logging due to blocked drain after rain", "Drain & Gutter"),
    ("Gutter aur nala jam ho gaya hai ganda pani beh raha hai", "Drain & Gutter"),
    ("Culvert under main road clogged with sludge and plastic", "Drain & Gutter"),
    ("Roadside drain wall collapsed and dirty water stagnating", "Drain & Gutter"),
    ("Sewer manhole overflowing continuously onto footpath", "Drain & Gutter"),
    ("Bad odour from uncleaned open nala behind school building", "Drain & Gutter"),
    ("Blocked drainage pipe creating stagnant sewage pond", "Drain & Gutter"),
    ("Drainage cleaning not done for months causing mosquito menace", "Drain & Gutter"),
    ("Sewage backflow inside ground floor bathrooms due to choked main line", "Drain & Gutter"),
    ("Choked roadside gutter overflowing every evening", "Drain & Gutter"),
    ("Missing concrete slab over deep open storm drain", "Drain & Gutter"),
    ("Open manhole on road posing severe hazard to pedestrians", "Drain & Gutter"),

    # Sanitation
    ("Huge garbage dump accumulated near community hall not cleared", "Sanitation"),
    ("Overflowing public dustbin spilling trash and litter everywhere", "Sanitation"),
    ("Sanitation workers have not collected household waste for five days", "Sanitation"),
    ("Foul smell and rotting waste heap outside apartment gate", "Sanitation"),
    ("Kachra and solid waste dumped on empty plot creating filth", "Sanitation"),
    ("Stray animals tearing open garbage bags scattered across street", "Sanitation"),
    ("Uncollected rubbish pile blocking corner and attracting flies", "Sanitation"),
    ("Public toilet in market area is extremely dirty and unhygienic", "Sanitation"),
    ("No street sweeping done in our lane for two weeks", "Sanitation"),
    ("Dead animal lying near dustbin causing unbearable stink", "Sanitation"),
    ("Garbage not picked up from our street for four days", "Sanitation"),
    ("Trash pile near my house attracting insects and stray dogs", "Sanitation"),
    ("Garbage collection van not arriving in sector 14 morning route", "Sanitation"),
    ("Plastic trash and food waste rotting on roadside", "Sanitation"),
    ("Municipal waste bin broken and garbage overflowing onto pavement", "Sanitation"),
    ("Unhygienic garbage dump near primary school wall", "Sanitation"),
    ("Market vegetable waste dumped in open without daily clearance", "Sanitation"),
    ("Stinking waste pile causing mosquito breeding and health risk", "Sanitation"),
    ("Sweeper absent and dry leaves plus litter piled up everywhere", "Sanitation"),
    ("Solid waste bins full to brim needing immediate sanitation pickup", "Sanitation"),

    # Street Light
    ("Street light pole 14 has broken bulb road completely dark at night", "Street Light"),
    ("Entire stretch of avenue has no street lights working since Monday", "Street Light"),
    ("Flickering LED street lamp creating dark blind spot near turn", "Street Light"),
    ("Electrical pole wires sparking near street light junction box", "Street Light"),
    ("Broken street lamp hanging dangerously from tilted pole", "Street Light"),
    ("Darkness on park road after sunset unsafe for women and elderly", "Street Light"),
    ("Street light not working outside colony main gate", "Street Light"),
    ("Pole light is off at night making lane pitch dark", "Street Light"),
    ("Transformer and feeder pillar fault knocked out all colony lights", "Street Light"),
    ("Fused streetlight bulb outside temple gate needs replacement", "Street Light"),
    ("Road par street light band hai raat ko bilkul andhera rehta hai", "Street Light"),
    ("Loose hanging live electric wire on street lamp pole", "Street Light"),
    ("High mast floodlight at chowk not glowing for ten days", "Street Light"),
    ("Solar street light battery dead and lamp not turning on", "Street Light"),
    ("Street light timer switch broken leaving lane pitch dark", "Street Light"),
    ("Three consecutive street light poles not functioning near bridge", "Street Light"),
    ("Damaged streetlight bracket after storm needs electrical repair", "Street Light"),
    ("Short circuit inside streetlight pole box emitting smoke", "Street Light"),
    ("Dim and blinking streetlights making pedestrian crossing risky", "Street Light"),
    ("No illumination on subway exit and approach road at night", "Street Light"),

    # Encroachment
    ("Illegal roadside stalls occupying entire pedestrian footpath", "Encroachment"),
    ("Unauthorized construction encroaching onto public street width", "Encroachment"),
    ("Shopkeepers extended counters blocking footpath and traffic lane", "Encroachment"),
    ("Hawkers and thelas parked permanently blocking hospital gate", "Encroachment"),
    ("Illegal tin shed and boundary wall built on municipal park land", "Encroachment"),
    ("Encroachment on sidewalk forcing pedestrians to walk on main road", "Encroachment"),
    ("Permanent ramp constructed by house owner blocking public lane", "Encroachment"),
    ("Illegal shop on footpath forcing walkers onto busy road", "Encroachment"),
    ("Roadside vendor blocking road and creating daily traffic jam", "Encroachment"),
    ("Someone built illegal ramp on street blocking drainage and traffic", "Encroachment"),
    ("Unauthorized vendors occupying bus bay and market entrance", "Encroachment"),
    ("Illegal commercial structure erected over government drain", "Encroachment"),
    ("Footpath par illegal kabza aur dukaan laga kar rasta band kiya hai", "Encroachment"),
    ("Abandoned vehicles and scrap dumped permanently occupying road space", "Encroachment"),
    ("Shop display boards and generators placed illegally on public pavement", "Encroachment"),
    ("Illegal boundary extension eating into green belt area", "Encroachment"),
    ("Street vendors blocking narrow lane preventing ambulance entry", "Encroachment"),
    ("Unauthorized warehouse shed constructed on public right of way", "Encroachment"),
    ("Concrete stairs built illegally onto municipal road outside shop", "Encroachment"),
    ("Encroachment by building material dump occupying half the street", "Encroachment"),
]


def extract_image_features(img: Image.Image) -> np.ndarray:
    """
    Extracts a 29-dimensional visual feature vector capturing color, luminance,
    spatial structure (top vs bottom, center vs border), edge density, and civic scene ratios.
    """
    rgb_img = img.convert("RGB").resize((64, 64), Image.Resampling.BILINEAR)
    arr = np.asarray(rgb_img, dtype=np.float32)

    r = arr[:, :, 0]
    g = arr[:, :, 1]
    b = arr[:, :, 2]

    v = np.max(arr, axis=2)
    mn = np.min(arr, axis=2)
    sat = np.where(v > 1e-3, (v - mn) / (v + 1e-3) * 255.0, 0.0)
    lum = 0.299 * r + 0.587 * g + 0.114 * b

    r_mean, g_mean, b_mean = float(r.mean()), float(g.mean()), float(b.mean())
    r_std, g_std, b_std = float(r.std()), float(g.std()), float(b.std())
    lum_mean, lum_std = float(lum.mean()), float(lum.std())
    sat_mean, sat_std = float(sat.mean()), float(sat.std())

    top_lum = float(lum[:26, :].mean())
    bot_lum = float(lum[26:, :].mean())
    top_sat = float(sat[:26, :].mean())
    bot_sat = float(sat[26:, :].mean())
    center_lum = float(lum[16:48, 16:48].mean())
    border_lum = float((lum[:16, :].mean() + lum[48:, :].mean()) * 0.5)

    gray_img = rgb_img.convert("L")
    edges = np.asarray(gray_img.filter(ImageFilter.FIND_EDGES), dtype=np.float32)
    edge_mean = float(edges.mean())
    edge_high_ratio = float((edges > 45).mean())
    edge_bot_mean = float(edges[32:, :].mean())
    edge_center_mean = float(edges[16:48, 16:48].mean())

    asphalt_gray_ratio = float(((np.abs(r - g) < 22) & (np.abs(g - b) < 22) & (lum > 35) & (lum < 165)).mean())
    dark_pit_center_ratio = float((lum[20:48, 18:46] < 62).mean())
    water_blue_ratio = float(((b > r + 10) & (b > g + 3) & (lum > 45)).mean())
    murky_drain_ratio = float(((lum < 120) & (g >= b - 4) & (r >= b - 4) & (sat < 105)).mean())
    garbage_clutter_ratio = float(((sat > 85) & (lum > 65) & (edges > 25)).mean())
    night_dark_ratio = float((lum < 48).mean())
    bright_glare_ratio = float((lum > 215).mean())
    top_bright_glare = float((lum[:28, :] > 210).mean())
    warm_stall_ratio = float(((r > g + 12) & (r > b + 20) & (lum > 75)).mean())

    return np.array([
        r_mean, g_mean, b_mean, r_std, g_std, b_std,
        lum_mean, lum_std, sat_mean, sat_std,
        top_lum, bot_lum, top_sat, bot_sat, center_lum, border_lum,
        edge_mean, edge_high_ratio, edge_bot_mean, edge_center_mean,
        asphalt_gray_ratio, dark_pit_center_ratio, water_blue_ratio,
        murky_drain_ratio, garbage_clutter_ratio, night_dark_ratio,
        bright_glare_ratio, top_bright_glare, warm_stall_ratio,
    ], dtype=np.float32)


def _generate_synthetic_civic_image(category: str, rng: np.random.Generator) -> Image.Image:
    """Renders varied synthetic 64x64 civic scenes with realistic lighting/blur/noise augmentations."""
    img = Image.new("RGB", (64, 64))
    draw = ImageDraw.Draw(img)

    if category == "Road & Potholes":
        sky_g = int(rng.integers(130, 228))
        draw.rectangle([0, 0, 64, 22], fill=(sky_g - 15, sky_g, min(255, sky_g + 25)))
        road_base = int(rng.integers(70, 138))
        draw.rectangle([0, 22, 64, 64], fill=(road_base, road_base + int(rng.integers(-5, 6)), road_base + int(rng.integers(-5, 6))))
        for _ in range(int(rng.integers(1, 3))):
            cx, cy = int(rng.integers(18, 46)), int(rng.integers(32, 54))
            rx, ry = int(rng.integers(7, 16)), int(rng.integers(5, 11))
            pit = int(rng.integers(18, 48))
            draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(pit, pit, pit + 2), outline=(max(0, road_base - 22), max(0, road_base - 22), max(0, road_base - 22)))
        if rng.random() > 0.35:
            draw.line([(int(rng.integers(5, 25)), int(rng.integers(25, 45))), (int(rng.integers(35, 60)), int(rng.integers(40, 62)))], fill=(40, 40, 40), width=1)

    elif category == "Drinking Water":
        bg = int(rng.integers(105, 180))
        draw.rectangle([0, 0, 64, 64], fill=(bg - 12, bg, min(255, bg + 22)))
        pipe_y = int(rng.integers(10, 30))
        draw.rectangle([0, pipe_y, int(rng.integers(26, 54)), pipe_y + 6], fill=(88, 102, 118))
        for _ in range(int(rng.integers(2, 5))):
            wx, wy = int(rng.integers(10, 52)), int(rng.integers(24, 56))
            wr = int(rng.integers(8, 20))
            b_val = int(rng.integers(180, 255))
            draw.ellipse([wx - wr, wy - wr // 2, wx + wr, wy + wr // 2], fill=(int(rng.integers(30, 95)), int(rng.integers(120, 185)), b_val))

    elif category == "Drain & Gutter":
        wall = int(rng.integers(95, 150))
        draw.rectangle([0, 0, 64, 64], fill=(wall, wall - 4, wall - 10))
        y1 = int(rng.integers(18, 32))
        y2 = int(rng.integers(45, 60))
        draw.rectangle([0, y1, 64, y2], fill=(int(rng.integers(40, 70)), int(rng.integers(46, 74)), int(rng.integers(28, 50))))
        for _ in range(int(rng.integers(3, 8))):
            sx, sy = int(rng.integers(4, 60)), int(rng.integers(y1 + 2, y2 - 2))
            draw.ellipse([sx - 4, sy - 2, sx + 4, sy + 2], fill=(int(rng.integers(62, 95)), int(rng.integers(70, 100)), int(rng.integers(36, 58))))

    elif category == "Sanitation":
        gnd = int(rng.integers(85, 152))
        draw.rectangle([0, 0, 64, 64], fill=(gnd, gnd - 5, gnd - 12))
        palette = [(220, 45, 45), (35, 165, 75), (235, 195, 35), (45, 115, 225), (235, 235, 235), (25, 25, 30), (215, 110, 30)]
        for _ in range(int(rng.integers(12, 24))):
            gx, gy = int(rng.integers(6, 58)), int(rng.integers(18, 58))
            gr = int(rng.integers(4, 10))
            col = palette[int(rng.integers(0, len(palette)))]
            draw.ellipse([gx - gr, gy - gr, gx + gr, gy + gr], fill=col)

    elif category == "Street Light":
        night = int(rng.integers(8, 32))
        draw.rectangle([0, 0, 64, 64], fill=(night, night + 2, night + 12))
        pole_x = int(rng.integers(20, 44))
        draw.line([(pole_x, 10), (pole_x, 62)], fill=(55, 58, 66), width=2)
        if rng.random() > 0.25:
            lx = pole_x + int(rng.integers(-6, 8))
            ly = int(rng.integers(10, 22))
            draw.ellipse([lx - 6, ly - 6, lx + 6, ly + 6], fill=(120, 110, 75))
            draw.ellipse([lx - 3, ly - 3, lx + 3, ly + 3], fill=(245, 235, 195))

    else:  # Encroachment
        draw.rectangle([0, 0, 64, 30], fill=(175, 200, 225))
        draw.rectangle([0, 30, 64, 64], fill=(120, 120, 125))
        stall_colors = [(205, 90, 45), (185, 65, 40), (215, 135, 45), (165, 85, 55)]
        c1 = stall_colors[int(rng.integers(0, len(stall_colors)))]
        x1, x2 = int(rng.integers(6, 18)), int(rng.integers(46, 60))
        draw.rectangle([x1, 14, x2, 52], fill=c1, outline=(85, 45, 25))
        draw.polygon([(x1 - 4, 16), (x2 + 4, 16), (x2, 8), (x1, 8)], fill=(225, 125, 40))

    if rng.random() > 0.55:
        img = img.filter(ImageFilter.GaussianBlur(radius=float(rng.uniform(0.3, 0.9))))

    arr = np.asarray(img, dtype=np.float32)
    # Global brightness jitter + realistic sensor noise
    arr = arr * float(rng.uniform(0.88, 1.12))
    noise = rng.normal(0, float(rng.uniform(4.0, 15.0)), size=arr.shape)
    arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB")


class IssueClassifier:
    def __init__(self):
        self.nlp_pipeline = None
        self.image_pipeline = None
        self._load_or_train_models()

    def _load_or_train_models(self):
        if os.path.exists(MODEL_CACHE_PATH):
            try:
                with open(MODEL_CACHE_PATH, "rb") as f:
                    bundle = pickle.load(f)
                self.nlp_pipeline = bundle["nlp_pipeline"]
                self.image_pipeline = bundle["image_pipeline"]
                return
            except Exception as e:
                print(f"Model cache reload fallback: {e}")

        self.train_models()

    def train_models(self):
        """Trains both the TF-IDF LogisticRegression NLP model and Soft-Voting Vision Ensemble."""
        texts = [t for t, _ in NLP_TRAINING_DATA]
        labels = [y for _, y in NLP_TRAINING_DATA]

        for cat, kws in KEYWORD_LEXICON.items():
            for kw in kws:
                texts.append(kw)
                labels.append(cat)

        self.nlp_pipeline = Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True, sublinear_tf=True, min_df=1)),
            ("clf", LogisticRegression(C=5.0, max_iter=600, random_state=42)),
        ])
        self.nlp_pipeline.fit(texts, labels)

        # Train Vision Ensemble (RandomForest + Neural Net MLP) on 1,200 samples
        rng = np.random.default_rng(42)
        X_img, y_img = [], []
        for cat in CATEGORIES:
            for _ in range(200):
                syn = _generate_synthetic_civic_image(cat, rng)
                X_img.append(extract_image_features(syn))
                y_img.append(cat)

        X_img_arr = np.vstack(X_img)
        voting = VotingClassifier(
            estimators=[
                ("rf", RandomForestClassifier(n_estimators=160, max_depth=14, random_state=42)),
                ("mlp", MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=450, random_state=42)),
            ],
            voting="soft",
        )
        self.image_pipeline = Pipeline([
            ("scaler", StandardScaler()),
            ("ens", voting),
        ])
        self.image_pipeline.fit(X_img_arr, y_img)

        os.makedirs(MODEL_DIR, exist_ok=True)
        try:
            with open(MODEL_CACHE_PATH, "wb") as f:
                pickle.dump({
                    "nlp_pipeline": self.nlp_pipeline,
                    "image_pipeline": self.image_pipeline,
                }, f)
        except Exception as e:
            print(f"Warning: could not cache models: {e}")

    def classify_text(self, text):
        """Predicts category & calibrated confidence using trained TF-IDF + disambiguating phrases."""
        if not text or not text.strip():
            return {
                "category": "Other",
                "confidence": 0.0,
                "dept": CATEGORY_TO_DEPT["Other"],
                "source": "nlp_model",
            }

        text_clean = text.strip()
        text_lower = text_clean.lower()

        probs = self.nlp_pipeline.predict_proba([text_clean])[0]
        classes = list(self.nlp_pipeline.classes_)
        score_map = {c: float(p) for c, p in zip(classes, probs)}

        # Keyword & phrase scoring (multi-word phrases carry higher specificity weight)
        kw_hits = {cat: 0.0 for cat in CATEGORIES}
        for cat, kws in KEYWORD_LEXICON.items():
            for kw in kws:
                if " " in kw:
                    if kw in text_lower:
                        kw_hits[cat] += 3.0
                else:
                    if re.search(rf"\b{re.escape(kw)}\b", text_lower):
                        kw_hits[cat] += 1.1

        # Specific phrase priority disambiguation
        for phrase, target_cat in PHRASE_PRIORITY_MAP.items():
            if phrase in text_lower:
                kw_hits[target_cat] += 4.5

        max_kw = max(kw_hits.values()) if kw_hits else 0.0
        if max_kw == 0.0 and len(text_clean.split()) <= 2:
            top_cat = max(score_map, key=score_map.get)
            if score_map[top_cat] < 0.30:
                return {
                    "category": "Other",
                    "confidence": 0.45,
                    "dept": CATEGORY_TO_DEPT["Other"],
                    "source": "nlp_model",
                }

        for cat in score_map:
            if max_kw > 0:
                score_map[cat] = score_map[cat] * 0.45 + (kw_hits.get(cat, 0.0) / (max_kw + 0.35)) * 0.55

        top_cat = max(score_map, key=score_map.get)
        sorted_scores = sorted(score_map.values(), reverse=True)
        raw_conf = sorted_scores[0]
        margin = sorted_scores[0] - (sorted_scores[1] if len(sorted_scores) > 1 else 0.0)

        confidence = round(min(0.98, max(0.58, 0.52 + raw_conf * 0.34 + margin * 0.14)), 2)

        return {
            "category": top_cat,
            "confidence": confidence,
            "dept": CATEGORY_TO_DEPT.get(top_cat, CATEGORY_TO_DEPT["Other"]),
            "source": "nlp_model",
        }

    def classify_image(self, photo_base64):
        """Predicts category & margin-calibrated confidence from image using trained Vision Ensemble."""
        if not photo_base64:
            return None

        try:
            b64 = photo_base64.split(",")[1] if "," in photo_base64 else photo_base64
            img = Image.open(io.BytesIO(base64.b64decode(b64)))
            feats = extract_image_features(img).reshape(1, -1)

            probs = self.image_pipeline.predict_proba(feats)[0]
            classes = list(self.image_pipeline.classes_)
            order = np.argsort(probs)[::-1]
            top_cat = classes[int(order[0])]
            top_prob = float(probs[int(order[0])])
            second_prob = float(probs[int(order[1])]) if len(order) > 1 else 0.0
            margin = top_prob - second_prob

            # Margin-aware calibration: ambiguous textures score ~0.50-0.64, clear scenes score ~0.75-0.96
            confidence = round(min(0.96, max(0.45, 0.36 + top_prob * 0.42 + margin * 0.22)), 2)

            return {
                "category": top_cat,
                "confidence": confidence,
                "dept": CATEGORY_TO_DEPT.get(top_cat, CATEGORY_TO_DEPT["Other"]),
                "source": "image_model",
            }
        except Exception as e:
            print(f"Image classify error: {e}")
            return None

    def classify(self, text="", photo_base64=""):
        """
        Evaluates both the trained NLP text model and trained Vision model,
        and selects whichever prediction has higher confidence (boosting if both agree).
        """
        has_text = bool(text and text.strip())
        has_photo = bool(photo_base64)

        text_res = self.classify_text(text) if has_text else None
        img_res = self.classify_image(photo_base64) if has_photo else None

        if text_res and img_res:
            if text_res["category"] == img_res["category"] and text_res["category"] != "Other":
                winner = dict(text_res if text_res["confidence"] >= img_res["confidence"] else img_res)
                winner["confidence"] = round(min(0.99, max(text_res["confidence"], img_res["confidence"]) + 0.05), 2)
                winner["source"] = "combined_agreement"
            elif text_res["category"] == "Other":
                winner = dict(img_res)
            elif img_res["confidence"] > text_res["confidence"]:
                winner = dict(img_res)
            else:
                winner = dict(text_res)

            winner["text_prediction"] = text_res
            winner["image_prediction"] = img_res
            return winner

        if img_res:
            res = dict(img_res)
            res["image_prediction"] = img_res
            res["text_prediction"] = None
            return res

        if text_res:
            res = dict(text_res)
            res["text_prediction"] = text_res
            res["image_prediction"] = None
            return res

        return {
            "category": "Other",
            "confidence": 0.5,
            "dept": CATEGORY_TO_DEPT["Other"],
            "source": "fallback",
            "text_prediction": None,
            "image_prediction": None,
        }


classifier_engine = IssueClassifier()
