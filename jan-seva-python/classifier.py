import re
import io
import base64
import numpy as np
from PIL import Image, ImageFilter
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from database import CATEGORY_TO_DEPT

CATEGORIES = [
    "Road & Potholes",
    "Drinking Water",
    "Drain & Gutter",
    "Sanitation",
    "Street Light",
    "Encroachment",
]

# Clean category-indexed training data & keywords (easy to read and expand)
CATEGORY_DATA = {
    "Road & Potholes": {
        "phrases": ["broken road", "damaged road", "road pothole", "big pothole", "speed breaker", "uneven road", "road crack"],
        "keywords": ["pothole", "potholes", "road", "crack", "asphalt", "highway", "pavement", "tar", "pit", "crater", "gaddha", "sadak"],
        "samples": [
            "Huge pothole on the main road causing traffic jams and vehicle damage",
            "Broken asphalt and deep pits near the market intersection",
            "Road surface completely damaged after rain with deep craters",
            "Multiple potholes on highway link road causing accidents",
            "Road caved in and tar layer peeled off near bus stand",
            "Broken road in my street needs urgent asphalt patching",
            "Road has a big pothole near the school gate",
            "Sadak toot gayi hai aur bade gaddhe ho gaye hain",
        ],
    },
    "Drinking Water": {
        "phrases": ["drinking water", "tap water", "water supply", "water pipe", "pipe burst", "pipe leaking", "no water", "water leakage"],
        "keywords": ["water", "drinking", "tap", "pipeline", "borewell", "tanker", "pani", "jal", "handpump", "chlorine"],
        "samples": [
            "Drinking water pipeline burst wasting thousands of liters daily",
            "Contaminated yellow muddy water coming from household taps",
            "No drinking water supply in our colony for three days",
            "Water pipe is leaking on the road wasting clean water",
            "Drinking water is dirty and smells bad from kitchen tap",
            "Low water pressure in morning supply hours",
            "Public handpump broken and borewell motor not working",
            "Pani ki pipeline phat gayi hai aur ganda pani aa raha hai",
        ],
    },
    "Drain & Gutter": {
        "phrases": ["gutter water", "drain water", "sewer water", "sewage water", "stagnant water", "water logging", "open manhole", "blocked drain", "open drain"],
        "keywords": ["drain", "gutter", "sewage", "clogged", "overflow", "overflowing", "nala", "sewer", "drainage", "sludge", "waterlogging", "manhole"],
        "samples": [
            "Open drain overflowing onto the street emitting foul sewage smell",
            "Blocked gutter and choked sewer line flooding residential alley",
            "Nala is completely clogged with silt causing severe waterlogging",
            "Open manhole on road with raw sewage spilling on the street",
            "Gutter water on street spreading foul odour and mosquitoes",
            "Drain is blocked and overflowing into nearby lanes",
            "Water logging due to blocked drain after rain",
            "Gutter aur nala jam ho gaya hai ganda pani beh raha hai",
        ],
    },
    "Sanitation": {
        "phrases": ["garbage dump", "garbage pile", "trash pile", "waste heap", "solid waste", "overflowing dustbin", "foul smell"],
        "keywords": ["garbage", "waste", "dump", "trash", "litter", "sanitation", "dustbin", "rubbish", "unhygienic", "stink", "filth", "kachra", "sweeping"],
        "samples": [
            "Huge garbage dump accumulated near community hall not cleared",
            "Overflowing public dustbin spilling trash and litter everywhere",
            "Garbage not picked up from our street for four days",
            "Trash pile near my house attracting flies and stray dogs",
            "Foul smell and rotting waste heap outside apartment gate",
            "Kachra and solid waste dumped on roadside creating filth",
            "Public toilet is very dirty and no street sweeping done",
            "Municipal waste bin broken and solid waste piling up",
        ],
    },
    "Street Light": {
        "phrases": ["street light", "pole light", "lamp post", "electric pole", "broken light", "no light", "flickering light"],
        "keywords": ["light", "lamp", "outage", "dark", "darkness", "bulb", "flickering", "bijli", "sparking", "streetlight", "pole"],
        "samples": [
            "Street light pole has broken bulb road completely dark at night",
            "Street light not working outside colony main gate",
            "Pole light is off at night making the lane pitch dark",
            "Flickering LED street lamp creating dark blind spot",
            "Electrical pole wires sparking near street light junction box",
            "Darkness on park road after sunset unsafe for pedestrians",
            "Road par street light band hai raat ko andhera rehta hai",
            "Fused streetlight bulb and dead solar lamp not glowing",
        ],
    },
    "Encroachment": {
        "phrases": ["illegal shop", "illegal stall", "illegal ramp", "illegal construction", "roadside vendor", "blocked footpath", "illegal kabza"],
        "keywords": ["encroachment", "encroach", "illegal", "unauthorized", "footpath", "hawker", "vendor", "obstruction", "stall", "thela", "kabza", "ramp"],
        "samples": [
            "Illegal roadside stalls occupying entire pedestrian footpath",
            "Unauthorized construction encroaching onto public street width",
            "Illegal shop on footpath forcing walkers onto busy road",
            "Roadside vendor blocking road and creating daily traffic jam",
            "Someone built illegal ramp on street blocking drainage and traffic",
            "Hawkers and thelas parked permanently blocking hospital gate",
            "Footpath par illegal kabza aur dukaan laga kar rasta band kiya hai",
            "Shopkeepers extended counters blocking sidewalk and lane",
        ],
    },
}

# Disambiguation rules when multiple categories share generic words like "water" or "road"
PHRASE_PRIORITY = {
    "gutter water": "Drain & Gutter",
    "drain water": "Drain & Gutter",
    "sewer water": "Drain & Gutter",
    "sewage water": "Drain & Gutter",
    "stagnant water": "Drain & Gutter",
    "water logging": "Drain & Gutter",
    "waterlogging": "Drain & Gutter",
    "open manhole": "Drain & Gutter",
    "drinking water": "Drinking Water",
    "tap water": "Drinking Water",
    "water supply": "Drinking Water",
    "water pipe": "Drinking Water",
    "pipe leaking": "Drinking Water",
    "no water": "Drinking Water",
    "street light": "Street Light",
    "pole light": "Street Light",
    "broken road": "Road & Potholes",
    "illegal shop": "Encroachment",
    "roadside vendor": "Encroachment",
    "illegal ramp": "Encroachment",
}


class IssueClassifier:
    def __init__(self):
        self.nlp_pipeline = self._build_nlp_model()
        self.image_model = self._build_image_model()

    def _build_nlp_model(self):
        """Trains a fast TF-IDF + LogisticRegression classifier from CATEGORY_DATA."""
        texts, labels = [], []
        for cat, data in CATEGORY_DATA.items():
            for item in data["samples"] + data["phrases"] + data["keywords"]:
                texts.append(item)
                labels.append(cat)

        model = Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True, sublinear_tf=True)),
            ("clf", LogisticRegression(C=5.0, max_iter=500, random_state=42)),
        ])
        model.fit(texts, labels)
        return model

    def _extract_image_signals(self, img: Image.Image) -> np.ndarray:
        """
        Extracts 6 intuitive visual ratios from a 64x64 image:
        [asphalt_gray, water_blue, murky_drain, colorful_trash, night_dark, warm_structure]
        """
        rgb = img.convert("RGB").resize((64, 64), Image.Resampling.BILINEAR)
        arr = np.asarray(rgb, dtype=np.float32)
        r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

        lum = 0.299 * r + 0.587 * g + 0.114 * b
        v = np.max(arr, axis=2)
        sat = np.where(v > 1, (v - np.min(arr, axis=2)) / (v + 1e-3) * 255.0, 0.0)
        edges = np.asarray(rgb.convert("L").filter(ImageFilter.FIND_EDGES), dtype=np.float32)

        asphalt_gray = float(((np.abs(r - g) < 15) & (np.abs(g - b) < 15) & (lum > 35) & (lum < 175)).mean())
        water_mask = (b > r + 10) & (b > g + 3) & (lum > 45)
        water_blue = float(water_mask.mean())
        murky_drain = float(((lum < 120) & ((r > b + 6) | (g > b + 6)) & (sat < 115)).mean())
        colorful_trash = float(((sat > 85) & (lum > 55) & (~water_mask)).mean())
        night_dark = float((lum < 50).mean())
        warm_structure = float(((r > g + 12) & (r > b + 20) & (lum > 75)).mean())

        return np.array([asphalt_gray, water_blue, murky_drain, colorful_trash, night_dark, warm_structure], dtype=np.float32)

    def _build_image_model(self):
        """Trains a lightweight LogisticRegression on augmented visual signal prototypes."""
        rng = np.random.default_rng(42)
        prototypes = {
            "Road & Potholes": [0.70, 0.05, 0.10, 0.05, 0.10, 0.05],
            "Drinking Water":  [0.10, 0.70, 0.05, 0.05, 0.05, 0.05],
            "Drain & Gutter":  [0.15, 0.05, 0.70, 0.08, 0.15, 0.05],
            "Sanitation":      [0.10, 0.08, 0.10, 0.70, 0.05, 0.15],
            "Street Light":    [0.05, 0.02, 0.10, 0.02, 0.85, 0.02],
            "Encroachment":    [0.15, 0.05, 0.08, 0.15, 0.05, 0.68],
        }
        X, y = [], []
        for cat, proto in prototypes.items():
            for _ in range(40):
                sample = np.clip(np.array(proto) + rng.normal(0, 0.08, size=6), 0.0, 1.0)
                X.append(sample)
                y.append(cat)

        model = LogisticRegression(C=1.5, max_iter=300, random_state=42)
        model.fit(np.vstack(X), y)
        return model

    def classify_text(self, text):
        if not text or not text.strip():
            return {"category": "Other", "confidence": 0.0, "dept": CATEGORY_TO_DEPT["Other"], "source": "nlp_model"}

        text_clean = text.strip()
        text_lower = text_clean.lower()

        probs = self.nlp_pipeline.predict_proba([text_clean])[0]
        scores = {cat: float(p) for cat, p in zip(self.nlp_pipeline.classes_, probs)}

        # Combine ML probability with clear phrase/keyword hits
        kw_hits = {cat: 0.0 for cat in CATEGORIES}
        for cat, data in CATEGORY_DATA.items():
            for phrase in data["phrases"]:
                if phrase in text_lower:
                    kw_hits[cat] += 3.0
            for kw in data["keywords"]:
                if re.search(rf"\b{re.escape(kw)}\b", text_lower):
                    kw_hits[cat] += 1.1

        for phrase, target_cat in PHRASE_PRIORITY.items():
            if phrase in text_lower:
                kw_hits[target_cat] += 4.5

        max_kw = max(kw_hits.values())
        if max_kw == 0.0 and len(text_clean.split()) <= 2 and max(scores.values()) < 0.30:
            return {"category": "Other", "confidence": 0.45, "dept": CATEGORY_TO_DEPT["Other"], "source": "nlp_model"}

        if max_kw > 0:
            for cat in scores:
                scores[cat] = scores[cat] * 0.45 + (kw_hits[cat] / (max_kw + 0.35)) * 0.55

        top_cat = max(scores, key=scores.get)
        ranked = sorted(scores.values(), reverse=True)
        margin = ranked[0] - ranked[1]
        confidence = round(min(0.98, max(0.58, 0.52 + ranked[0] * 0.34 + margin * 0.14)), 2)

        return {
            "category": top_cat,
            "confidence": confidence,
            "dept": CATEGORY_TO_DEPT.get(top_cat, CATEGORY_TO_DEPT["Other"]),
            "source": "nlp_model",
        }

    def classify_image(self, photo_base64):
        if not photo_base64:
            return None

        try:
            b64 = photo_base64.split(",")[1] if "," in photo_base64 else photo_base64
            img = Image.open(io.BytesIO(base64.b64decode(b64)))
            signals = self._extract_image_signals(img).reshape(1, -1)

            probs = self.image_model.predict_proba(signals)[0]
            classes = list(self.image_model.classes_)
            order = np.argsort(probs)[::-1]
            top_cat = classes[int(order[0])]
            top_prob = float(probs[int(order[0])])
            margin = top_prob - float(probs[int(order[1])])
            signal_strength = min(1.0, float(signals.max()) / 0.55)

            raw_conf = 0.36 + (top_prob * 0.38 + margin * 0.20) * (0.45 + 0.55 * signal_strength)
            confidence = round(min(0.95, max(0.45, raw_conf)), 2)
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
        """Runs both NLP and Image models and selects the prediction with higher confidence."""
        text_res = self.classify_text(text) if (text and text.strip()) else None
        img_res = self.classify_image(photo_base64) if photo_base64 else None

        if text_res and img_res:
            if text_res["category"] == img_res["category"] and text_res["category"] != "Other":
                winner = dict(text_res if text_res["confidence"] >= img_res["confidence"] else img_res)
                winner["confidence"] = round(min(0.99, max(text_res["confidence"], img_res["confidence"]) + 0.05), 2)
                winner["source"] = "combined_agreement"
            elif text_res["category"] == "Other" or img_res["confidence"] > text_res["confidence"]:
                winner = dict(img_res)
            else:
                winner = dict(text_res)

            winner["text_prediction"] = text_res
            winner["image_prediction"] = img_res
            return winner

        if img_res:
            return {**img_res, "image_prediction": img_res, "text_prediction": None}
        if text_res:
            return {**text_res, "text_prediction": text_res, "image_prediction": None}

        return {
            "category": "Other",
            "confidence": 0.5,
            "dept": CATEGORY_TO_DEPT["Other"],
            "source": "fallback",
            "text_prediction": None,
            "image_prediction": None,
        }


classifier_engine = IssueClassifier()
