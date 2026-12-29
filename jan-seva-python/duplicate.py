import base64
import hashlib
import io
try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


def compute_phash_from_base64(base64_str):
    """
    Computes a 64-bit binary difference hash (32 horizontal + 32 vertical gradient bits)
    from a base64 image data URL. Falls back to SHA-256 tag for flat/uniform images.
    """
    if not base64_str or not HAS_PIL:
        return ""

    try:
        if ',' in base64_str:
            base64_str = base64_str.split(',')[1]

        image_bytes = base64.b64decode(base64_str)
        img = Image.open(io.BytesIO(image_bytes)).convert('L')

        # 32 horizontal gradient bits (9x4 -> 8*4 = 32)
        h_pixels = list(img.resize((9, 4), Image.Resampling.LANCZOS).getdata())
        h_bits = [
            '1' if h_pixels[r * 9 + c] > h_pixels[r * 9 + c + 1] else '0'
            for r in range(4) for c in range(8)
        ]

        # 32 vertical gradient bits (8x5 -> 8*4 = 32)
        v_pixels = list(img.resize((8, 5), Image.Resampling.LANCZOS).getdata())
        v_bits = [
            '1' if v_pixels[r * 8 + c] > v_pixels[(r + 1) * 8 + c] else '0'
            for r in range(4) for c in range(8)
        ]

        bit_hash = "".join(h_bits + v_bits)
        if len(set(bit_hash)) == 1:
            return "sha:" + hashlib.sha256(image_bytes).hexdigest()[:60]
        return bit_hash
    except Exception as e:
        print(f"pHash error: {e}")
        return ""


def hamming_distance(hash1, hash2):
    """Computes Hamming distance between two binary hash strings."""
    if not hash1 or not hash2 or len(hash1) != len(hash2):
        return 999
    if hash1.startswith("sha:") or hash2.startswith("sha:"):
        return 0 if hash1 == hash2 else 999
    return sum(c1 != c2 for c1, c2 in zip(hash1, hash2))


def check_duplicate_image(new_hash, existing_records, threshold=4):
    """
    Compares new_hash against a list of tuples/dict (id, photo_hash).
    Returns (is_duplicate: bool, existing_id: str/None, distance: int)
    """
    if not new_hash or len(new_hash) != 64:
        return False, None, 999

    min_dist = 999
    dup_id = None

    for rec in existing_records:
        rec_hash = rec['photo_hash'] if isinstance(rec, dict) else rec[1]
        rec_id = rec['id'] if isinstance(rec, dict) else rec[0]

        if rec_hash and len(rec_hash) == 64:
            dist = hamming_distance(new_hash, rec_hash)
            if dist < min_dist:
                min_dist = dist
                dup_id = rec_id

    if min_dist < threshold:
        return True, dup_id, min_dist
    return False, None, min_dist
