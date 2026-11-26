"""Modular Knowledge Base Retrieval & Response Engine for Customer Support."""

from __future__ import annotations

import difflib
import math
import re
import threading
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Set, Tuple

from app.models import (
    ChatResponse,
    FAQ,
    FAQCitation,
    KnowledgeBaseData,
    Product,
    ProductCitation,
)
from app.session_manager import SessionContext, SessionManager


STOPWORDS: Set[str] = {
    "apa",
    "apakah",
    "yang",
    "ada",
    "saja",
    "aja",
    "ini",
    "itu",
    "di",
    "ke",
    "dari",
    "dan",
    "atau",
    "untuk",
    "buat",
    "dengan",
    "sama",
    "tolong",
    "bisa",
    "boleh",
    "saya",
    "aku",
    "kami",
    "kita",
    "mau",
    "ingin",
    "cari",
    "carikan",
    "tanya",
    "info",
    "informasi",
    "tentang",
    "mengenai",
    "dong",
    "kak",
    "min",
    "admin",
    "ya",
    "yah",
    "nih",
    "sih",
    "gimana",
    "bagaimana",
    "berapa",
    "kapan",
    "mana",
    "tidak",
    "gak",
    "nggak",
    "ga",
    "masih",
    "sudah",
    "belum",
    "the",
    "is",
    "are",
    "a",
    "an",
    "of",
    "for",
    "to",
    "in",
    "on",
    "me",
    "nya",
}

SYNONYM_MAP: Dict[str, str] = {
    "ongkir": "pengiriman",
    "ekspedisi": "pengiriman",
    "kurir": "pengiriman",
    "kirim": "pengiriman",
    "dikirim": "pengiriman",
    "antar": "pengiriman",
    "hp": "smartphone",
    "hape": "smartphone",
    "ponsel": "smartphone",
    "handphone": "smartphone",
    "spek": "spesifikasi",
    "spec": "spesifikasi",
    "specs": "spesifikasi",
    "detail": "spesifikasi",
    "fitur": "spesifikasi",
    "hrg": "harga",
    "price": "harga",
    "biaya": "harga",
    "tarif": "harga",
    "ready": "stok",
    "tersedia": "stok",
    "ketersediaan": "stok",
    "sisa": "stok",
    "stock": "stok",
    "warranty": "garansi",
    "bergaransi": "garansi",
    "klaim": "garansi",
    "servis": "garansi",
    "service": "garansi",
    "kembalikan": "retur",
    "kembali": "retur",
    "pengembalian": "retur",
    "tukar": "retur",
    "refund": "retur",
    "komplain": "retur",
    "bayar": "pembayaran",
    "dibayarkan": "pembayaran",
    "transfer": "pembayaran",
    "va": "pembayaran",
    "qris": "pembayaran",
    "cicil": "pembayaran",
    "cicilan": "pembayaran",
    "kredit": "pembayaran",
    "cod": "pembayaran",
    "headset": "headphone",
    "earphone": "earbuds",
    "tws": "earbuds",
    "notebook": "laptop",
    "komputer": "laptop",
    "adaptor": "charger",
    "cas": "charger",
    "casan": "charger",
    "lacak": "resi",
    "tracking": "resi",
    "paket": "pengiriman",
    "warna": "varian",
    "berwarna": "varian",
    "model": "varian",
    "pilihan": "varian",
    "ori": "original",
    "asli": "original",
    "diskon": "promo",
    "potongan": "promo",
}

GREETING_TERMS: Set[str] = {
    "halo",
    "hai",
    "hello",
    "hi",
    "pagi",
    "siang",
    "sore",
    "malam",
    "permisi",
    "assalamualaikum",
    "selamat",
}

THANKS_TERMS: Set[str] = {
    "terima",
    "kasih",
    "makasih",
    "thanks",
    "thank",
    "thx",
    "mantap",
    "oke",
    "ok",
    "sip",
}

FOLLOWUP_PRONOUNS: Set[str] = {
    "itu",
    "ini",
    "tersebut",
    "produknya",
    "barangnya",
    "stoknya",
    "harganya",
    "garansinya",
    "warnanya",
    "variannya",
    "spesifikasinya",
    "speknya",
    "detailnya",
    "ukurannya",
    "baterainya",
}


def format_idr(amount: int) -> str:
    """Format an integer amount into Indonesian Rupiah string."""
    return f"Rp {amount:,}".replace(",", ".")


def _strip_affix(token: str) -> str:
    """Apply conservative Indonesian suffix trimming for better recall."""
    for suffix in ("nya", "ku", "mu"):
        if len(token) > len(suffix) + 3 and token.endswith(suffix):
            return token[: -len(suffix)]
    return token


def normalize_tokens(text: str, *, drop_stopwords: bool = True) -> List[str]:
    """Tokenize, normalize synonyms, and optionally drop stopwords."""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    raw_tokens = cleaned.split()
    result: List[str] = []
    for raw in raw_tokens:
        base = _strip_affix(raw)
        mapped = SYNONYM_MAP.get(raw) or SYNONYM_MAP.get(base) or base
        if drop_stopwords and (raw in STOPWORDS or mapped in STOPWORDS):
            continue
        if len(mapped) == 1 and not mapped.isdigit():
            continue
        result.append(mapped)
    return result


def _parse_money_value(num_str: str, unit: Optional[str]) -> Optional[int]:
    """Parse Indonesian shorthand amounts like '1.5 juta', '500rb', '2jt'."""
    cleaned = num_str.strip()
    if not cleaned:
        return None

    # Handle thousand separators like 1.500.000 vs decimal like 1.5 or 1,5
    if unit:
        normalized = cleaned.replace(",", ".")
        # If multiple dots, e.g. 1.500.000, remove dots
        if normalized.count(".") > 1:
            normalized = normalized.replace(".", "")
        try:
            value = float(normalized)
        except ValueError:
            return None
        u = unit.lower()
        if u in {"jt", "juta"}:
            return int(value * 1_000_000)
        if u in {"rb", "ribu", "k"}:
            return int(value * 1_000)
        return int(value)

    digits_only = re.sub(r"[.,]", "", cleaned)
    try:
        return int(digits_only)
    except ValueError:
        return None


def extract_price_filter(text: str) -> Tuple[Optional[int], Optional[int], Optional[str]]:
    """Extract (min_price, max_price, sort_preference) from natural Indonesian queries."""
    lowered = text.lower()
    sort_pref: Optional[str] = None
    if any(kw in lowered for kw in ("termurah", "paling murah", "terjangkau", "ekonomis")):
        sort_pref = "asc"
    elif any(kw in lowered for kw in ("termahal", "paling mahal", "flagship", "tertinggi")):
        sort_pref = "desc"

    amount_pat = r"(?:rp\.?\s*)?(\d+(?:[.,]\d+)*)\s*(juta|jt|ribu|rb|k)?"

    # Range: "antara X sampai Y" / "X - Y"
    range_match = re.search(
        rf"(?:antara|dari)\s+{amount_pat}\s+(?:sampai|hingga|sd|ke|-)\s+{amount_pat}",
        lowered,
    )
    if range_match:
        low = _parse_money_value(range_match.group(1), range_match.group(2))
        high = _parse_money_value(range_match.group(3), range_match.group(4))
        if low is not None and high is not None:
            return (min(low, high), max(low, high), sort_pref)

    # Max price: "di bawah X", "kurang dari X", "maksimal X", "budget X", "< X"
    max_match = re.search(
        rf"(?:di\s*bawah|dibawah|kurang\s+dari|maksimal|maks|max|budget|under|<)\s*{amount_pat}",
        lowered,
    )
    if max_match:
        high = _parse_money_value(max_match.group(1), max_match.group(2))
        if high is not None and high >= 1000:
            return (None, high, sort_pref)

    # Min price: "di atas X", "lebih dari X", "minimal X", "> X"
    min_match = re.search(
        rf"(?:di\s*atas|diatas|lebih\s+dari|minimal|min|>)\s*{amount_pat}",
        lowered,
    )
    if min_match:
        low = _parse_money_value(min_match.group(1), min_match.group(2))
        if low is not None and low >= 1000:
            return (low, None, sort_pref)

    return (None, None, sort_pref)


@dataclass
class _IndexedDoc:
    doc_type: str  # "product" | "faq"
    doc_id: str
    tokens: List[str]
    tf: Dict[str, float]
    length: float
    title_lower: str
    category_lower: str


class KnowledgeBaseEngine:
    """Searches the Knowledge Base and builds grounded, non-hallucinated responses."""

    CONFIDENCE_THRESHOLD = 0.22

    def __init__(self, kb_data: KnowledgeBaseData, session_manager: SessionManager) -> None:
        self._lock = threading.RLock()
        self._sessions = session_manager
        self._kb: KnowledgeBaseData = kb_data
        self._products_by_id: Dict[str, Product] = {}
        self._faqs_by_id: Dict[str, FAQ] = {}
        self._docs: List[_IndexedDoc] = []
        self._idf: Dict[str, float] = {}
        self._avg_len: float = 1.0
        self._vocab: Set[str] = set()
        self.rebuild_index(kb_data)

    def rebuild_index(self, kb_data: KnowledgeBaseData) -> None:
        """Rebuild the BM25 search index from the latest knowledge base snapshot."""
        with self._lock:
            self._rebuild_index_locked(kb_data)

    def _rebuild_index_locked(self, kb_data: KnowledgeBaseData) -> None:
        self._kb = kb_data
        self._products_by_id = {p.id: p for p in kb_data.products}
        self._faqs_by_id = {f.id: f for f in kb_data.faqs}

        docs: List[_IndexedDoc] = []
        for product in kb_data.products:
            weighted_tokens: List[str] = []
            name_tokens = normalize_tokens(product.name)
            cat_tag_tokens = normalize_tokens(
                f"{product.category} {' '.join(product.tags)}"
            )
            detail_text = " ".join(
                [
                    product.description,
                    product.warranty,
                    " ".join(product.variants),
                    " ".join(f"{k} {v}" for k, v in product.specs.items()),
                ]
            )
            detail_tokens = normalize_tokens(detail_text)

            weighted_tokens.extend(name_tokens * 3)
            weighted_tokens.extend(cat_tag_tokens * 2)
            weighted_tokens.extend(detail_tokens)

            tf: Dict[str, float] = {}
            for tok in weighted_tokens:
                tf[tok] = tf.get(tok, 0.0) + 1.0

            docs.append(
                _IndexedDoc(
                    doc_type="product",
                    doc_id=product.id,
                    tokens=weighted_tokens,
                    tf=tf,
                    length=float(max(len(weighted_tokens), 1)),
                    title_lower=product.name.lower(),
                    category_lower=product.category.lower(),
                )
            )

        for faq in kb_data.faqs:
            weighted_tokens = []
            q_tokens = normalize_tokens(faq.question)
            cat_tag_tokens = normalize_tokens(f"{faq.category} {' '.join(faq.tags)}")
            ans_tokens = normalize_tokens(faq.answer)

            weighted_tokens.extend(q_tokens * 3)
            weighted_tokens.extend(cat_tag_tokens * 2)
            weighted_tokens.extend(ans_tokens)

            tf = {}
            for tok in weighted_tokens:
                tf[tok] = tf.get(tok, 0.0) + 1.0

            docs.append(
                _IndexedDoc(
                    doc_type="faq",
                    doc_id=faq.id,
                    tokens=weighted_tokens,
                    tf=tf,
                    length=float(max(len(weighted_tokens), 1)),
                    title_lower=faq.question.lower(),
                    category_lower=faq.category.lower(),
                )
            )

        self._docs = docs
        num_docs = max(len(docs), 1)
        df: Dict[str, int] = {}
        vocab: Set[str] = set()
        total_len = 0.0

        for doc in docs:
            total_len += doc.length
            unique_terms = set(doc.tf.keys())
            vocab.update(unique_terms)
            for term in unique_terms:
                df[term] = df.get(term, 0) + 1

        self._avg_len = total_len / num_docs if docs else 1.0
        self._vocab = vocab
        self._idf = {
            term: math.log(1.0 + (num_docs - freq + 0.5) / (freq + 0.5))
            for term, freq in df.items()
        }

    def _expand_fuzzy_tokens(self, query_tokens: List[str]) -> List[Tuple[str, float]]:
        """Return (token, weight) pairs including close typo matches from KB vocabulary."""
        expanded: List[Tuple[str, float]] = []
        seen: Set[str] = set()

        for tok in query_tokens:
            if tok not in seen:
                expanded.append((tok, 1.0))
                seen.add(tok)

            if tok not in self._vocab and len(tok) >= 4:
                matches = difflib.get_close_matches(tok, self._vocab, n=2, cutoff=0.78)
                for match in matches:
                    if match not in seen:
                        expanded.append((match, 0.75))
                        seen.add(match)

        return expanded

    def _score_doc(
        self,
        doc: _IndexedDoc,
        weighted_query: Sequence[Tuple[str, float]],
        raw_lower: str,
    ) -> float:
        """Compute BM25 + direct title/category phrase boost."""
        k1 = 1.4
        b = 0.65
        score = 0.0

        for term, q_weight in weighted_query:
            tf = doc.tf.get(term, 0.0)
            if tf <= 0.0:
                continue
            idf = self._idf.get(term, 0.5)
            denom = tf + k1 * (1.0 - b + b * (doc.length / self._avg_len))
            score += q_weight * idf * ((tf * (k1 + 1.0)) / denom)

        # Normalize roughly by query length so confidence threshold stays consistent
        if weighted_query:
            score /= max(len(weighted_query) * 1.4, 1.0)

        # Strong boost if product name or category appears explicitly in query
        if doc.doc_type == "product":
            if doc.title_lower in raw_lower:
                score += 1.25
            else:
                # Check significant name words (e.g., "aerobook", "soundpulse", "k75", "lumina")
                name_words = [w for w in re.split(r"\s+", doc.title_lower) if len(w) >= 3]
                matched_words = sum(1 for w in name_words if w in raw_lower)
                if matched_words >= 2 or (matched_words == 1 and len(name_words) <= 2):
                    score += 0.65
                elif matched_words == 1:
                    score += 0.25

        if doc.category_lower and doc.category_lower in raw_lower:
            score += 0.35

        return score

    @staticmethod
    def _to_citation(product: Product) -> ProductCitation:
        return ProductCitation(
            id=product.id,
            name=product.name,
            category=product.category,
            price=product.price,
            stock=product.stock,
            warranty=product.warranty,
            variants=product.variants,
            specs=product.specs,
            description=product.description,
        )

    @staticmethod
    def _to_faq_citation(faq: FAQ) -> FAQCitation:
        return FAQCitation(id=faq.id, category=faq.category, question=faq.question)

    def _detect_attributes(self, raw_lower: str, query_tokens: Sequence[str]) -> Set[str]:
        attrs: Set[str] = set()
        tok_set = set(query_tokens)
        if "harga" in tok_set or any(k in raw_lower for k in ("berapa", "murah", "mahal", "rp")):
            attrs.add("price")
        if "stok" in tok_set or any(k in raw_lower for k in ("ready", "tersedia", "habis", "sisa")):
            attrs.add("stock")
        if "spesifikasi" in tok_set or any(
            k in raw_lower for k in ("spek", "spec", "ram", "ssd", "prosesor", "baterai", "layar", "fitur")
        ):
            attrs.add("specs")
        if "garansi" in tok_set:
            attrs.add("warranty")
        if "varian" in tok_set or any(k in raw_lower for k in ("warna", "ukuran", "pilihan")):
            attrs.add("variants")
        return attrs

    def _is_greeting_only(self, raw_tokens: List[str]) -> bool:
        if not raw_tokens:
            return False
        meaningful = [t for t in raw_tokens if t not in GREETING_TERMS and t not in STOPWORDS]
        has_greeting = any(t in GREETING_TERMS for t in raw_tokens)
        return has_greeting and len(meaningful) == 0

    def _is_thanks_only(self, raw_tokens: List[str]) -> bool:
        if not raw_tokens:
            return False
        meaningful = [t for t in raw_tokens if t not in THANKS_TERMS and t not in STOPWORDS]
        has_thanks = any(t in THANKS_TERMS for t in raw_tokens)
        return has_thanks and len(meaningful) == 0

    def _is_catalog_overview(self, raw_lower: str, query_tokens: List[str]) -> bool:
        overview_phrases = (
            "produk apa saja",
            "daftar produk",
            "semua produk",
            "katalog",
            "jual apa",
            "kategori apa",
            "lihat produk",
            "rekomendasi produk",
        )
        if any(phrase in raw_lower for phrase in overview_phrases):
            return True
        if set(query_tokens) <= {"produk", "daftar", "katalog", "toko", "kategori"} and query_tokens:
            return True
        return False

    def _format_product_answer(self, product: Product, attrs: Set[str]) -> str:
        stock_text = (
            f"Tersedia ({product.stock} unit)" if product.stock > 0 else "Stok Habis (0 unit)"
        )
        variants_text = ", ".join(product.variants) if product.variants else "Standar"

        if attrs == {"price"}:
            return (
                f"Harga **{product.name}** adalah **{format_idr(product.price)}**.\n"
                f"- Status Stok: {stock_text}\n"
                f"- Varian tersedia: {variants_text}"
            )
        if attrs == {"stock"}:
            if product.stock > 0:
                return (
                    f"**{product.name}** saat ini **tersedia ({product.stock} unit)** "
                    f"dengan harga **{format_idr(product.price)}**.\n"
                    f"- Pilihan varian: {variants_text}"
                )
            return (
                f"Mohon maaf, stok **{product.name}** saat ini **sedang habis (0 unit)**. "
                f"Anda dapat menghubungi CS kami untuk estimasi restock atau memilih produk serupa."
            )
        if attrs == {"warranty"}:
            return (
                f"Informasi garansi untuk **{product.name}**:\n"
                f"- **{product.warranty}**\n"
                f"- Untuk klaim, siapkan nomor invoice dan hubungi CS atau service center resmi terkait."
            )
        if attrs == {"variants"}:
            return (
                f"Pilihan varian/warna untuk **{product.name}**:\n"
                f"- {variants_text}\n"
                f"- Harga: **{format_idr(product.price)}** | Stok: {stock_text}"
            )

        spec_lines = "\n".join(f"  - {k}: {v}" for k, v in product.specs.items())
        return (
            f"Berikut informasi lengkap mengenai **{product.name}** ({product.category}):\n\n"
            f"{product.description}\n\n"
            f"- **Harga**: {format_idr(product.price)}\n"
            f"- **Stok**: {stock_text}\n"
            f"- **Varian**: {variants_text}\n"
            f"- **Garansi**: {product.warranty}\n"
            + (f"- **Spesifikasi Utama**:\n{spec_lines}" if spec_lines else "")
        )

    def _handle_comparison(
        self, scored_products: List[Tuple[Product, float]], session_id: str
    ) -> ChatResponse:
        top_two = [p for p, score in scored_products if score >= 0.25][:2]
        if len(top_two) < 2:
            top_two = [p for p, _ in scored_products[:2]]

        if len(top_two) < 2:
            return self._fallback_response(session_id)

        p1, p2 = top_two[0], top_two[1]
        lines = [
            f"Berikut perbandingan **{p1.name}** vs **{p2.name}**:\n",
            f"**1. {p1.name}** ({p1.category})",
            f"- Harga: {format_idr(p1.price)} | Stok: {p1.stock} unit",
            f"- Garansi: {p1.warranty}",
            *[f"- {k}: {v}" for k, v in list(p1.specs.items())[:4]],
            "",
            f"**2. {p2.name}** ({p2.category})",
            f"- Harga: {format_idr(p2.price)} | Stok: {p2.stock} unit",
            f"- Garansi: {p2.warranty}",
            *[f"- {k}: {v}" for k, v in list(p2.specs.items())[:4]],
        ]
        self._sessions.update(
            session_id,
            last_product_id=p1.id,
            last_product_ids=[p1.id, p2.id],
            last_intent="compare",
        )
        return ChatResponse(
            session_id=session_id,
            reply="\n".join(lines),
            citations=[self._to_citation(p1), self._to_citation(p2)],
            is_fallback=False,
            confidence=0.9,
            suggested_followups=[
                f"Apakah {p1.name} ready stok?",
                f"Apakah {p2.name} ready stok?",
                "Bagaimana kebijakan garansinya?",
            ],
        )

    def _cs_contact_hint(self) -> str:
        for faq in self._kb.faqs:
            if "cs" in faq.tags or "layanan" in faq.category.lower():
                return faq.answer
        return (
            "Silakan hubungi Customer Service kami pada jam operasional "
            "untuk bantuan lebih lanjut."
        )

    def _fallback_response(self, session_id: str) -> ChatResponse:
        categories = sorted({p.category for p in self._kb.products})
        cat_str = ", ".join(categories) if categories else "Produk Toko"
        faq_topics = ", ".join(sorted({f.category for f in self._kb.faqs}))
        cs_hint = self._cs_contact_hint()

        reply = (
            "Maaf, saya belum menemukan informasi yang sesuai di knowledge base produk kami "
            "untuk pertanyaan tersebut.\n\n"
            f"- **Kategori produk tersedia**: {cat_str}\n"
            + (f"- **Topik kebijakan toko**: {faq_topics}\n\n" if faq_topics else "\n")
            + f"Jika Anda memerlukan bantuan khusus, Anda dapat menghubungi CS manusia kami:\n{cs_hint}"
        )
        return ChatResponse(
            session_id=session_id,
            reply=reply,
            citations=[],
            faq_citations=[],
            is_fallback=True,
            confidence=0.0,
            suggested_followups=[
                "Produk apa saja yang tersedia?",
                "Bagaimana kebijakan pengiriman & ongkir?",
                "Bagaimana cara klaim garansi?",
            ],
        )

    def answer(self, session_id: str, message: str) -> ChatResponse:
        """Process a customer query against the KB and conversation session context."""
        with self._lock:
            return self._answer_locked(session_id, message)

    def _answer_locked(self, session_id: str, message: str) -> ChatResponse:
        raw_lower = message.lower().strip()
        raw_tokens = re.findall(r"[a-z0-9]+", raw_lower)
        ctx: SessionContext = self._sessions.get(session_id)

        if self._is_greeting_only(raw_tokens):
            self._sessions.update(session_id, last_intent="greeting")
            return ChatResponse(
                session_id=session_id,
                reply=(
                    f"Halo! Selamat datang di **{self._kb.store_name}** 👋\n\n"
                    "Saya asisten customer support virtual Anda. Silakan tanyakan seputar "
                    "harga, stok, spesifikasi produk, rekomendasi gadget, atau kebijakan "
                    "pengiriman, pembayaran, dan garansi."
                ),
                confidence=1.0,
                suggested_followups=[
                    "Produk apa saja yang tersedia?",
                    "Apakah ada headphone wireless di bawah 1 juta?",
                    "Bagaimana kebijakan pengiriman & ongkir?",
                ],
            )

        if self._is_thanks_only(raw_tokens):
            self._sessions.update(session_id, last_intent="thanks")
            return ChatResponse(
                session_id=session_id,
                reply=(
                    f"Sama-sama! Senang bisa membantu Anda di **{self._kb.store_name}**. "
                    "Jika ada pertanyaan lain tentang produk atau pesanan, silakan tulis kapan saja."
                ),
                confidence=1.0,
                suggested_followups=[
                    "Produk apa saja yang tersedia?",
                    "Bagaimana cara melacak pesanan?",
                ],
            )

        query_tokens = normalize_tokens(message, drop_stopwords=True)
        attrs = self._detect_attributes(raw_lower, query_tokens)
        min_price, max_price, sort_pref = extract_price_filter(message)

        if self._is_catalog_overview(raw_lower, query_tokens) and min_price is None and max_price is None:
            products = self._kb.products
            if not products:
                return self._fallback_response(session_id)

            lines = [f"Berikut daftar produk yang tersedia di **{self._kb.store_name}**:\n"]
            for p in products:
                status = f"Stok: {p.stock}" if p.stock > 0 else "Stok Habis"
                lines.append(
                    f"- **{p.name}** ({p.category}) — **{format_idr(p.price)}** · {status}"
                )
            self._sessions.update(session_id, last_intent="catalog", clear_product=True)
            sample = products[0]
            return ChatResponse(
                session_id=session_id,
                reply="\n".join(lines),
                citations=[self._to_citation(p) for p in products[:4]],
                confidence=0.95,
                suggested_followups=[
                    f"Spesifikasi {sample.name}",
                    "Produk di bawah 1 juta",
                    "Bagaimana kebijakan garansi?",
                ],
            )

        weighted_query = self._expand_fuzzy_tokens(query_tokens)

        product_scores: List[Tuple[Product, float]] = []
        faq_scores: List[Tuple[FAQ, float]] = []

        for doc in self._docs:
            score = self._score_doc(doc, weighted_query, raw_lower)
            if doc.doc_type == "product":
                prod = self._products_by_id.get(doc.doc_id)
                if prod is not None:
                    product_scores.append((prod, score))
            else:
                faq = self._faqs_by_id.get(doc.doc_id)
                if faq is not None:
                    faq_scores.append((faq, score))

        product_scores.sort(key=lambda x: x[1], reverse=True)
        faq_scores.sort(key=lambda x: x[1], reverse=True)

        # Handle price/budget filtered search (e.g., "headphone di bawah 1 juta", "produk termurah")
        if min_price is not None or max_price is not None or sort_pref is not None:
            filtered = list(self._kb.products)
            if min_price is not None:
                filtered = [p for p in filtered if p.price >= min_price]
            if max_price is not None:
                filtered = [p for p in filtered if p.price <= max_price]

            # If user also mentioned a category or product keyword, narrow down when matches exist
            score_map = {p.id: s for p, s in product_scores}
            non_price_tokens = [
                t for t in query_tokens if t not in {"harga", "produk", "barang", "juta", "ribu"}
            ]
            if non_price_tokens:
                relevant = [p for p in filtered if score_map.get(p.id, 0.0) >= 0.15]
                if relevant:
                    filtered = relevant

            if sort_pref == "asc":
                filtered.sort(key=lambda p: p.price)
            elif sort_pref == "desc":
                filtered.sort(key=lambda p: p.price, reverse=True)
            else:
                filtered.sort(key=lambda p: score_map.get(p.id, 0.0), reverse=True)

            if not filtered:
                return ChatResponse(
                    session_id=session_id,
                    reply=(
                        "Saat ini tidak ada produk dalam knowledge base kami yang cocok "
                        "dengan rentang harga tersebut."
                    ),
                    is_fallback=False,
                    confidence=0.75,
                    suggested_followups=[
                        "Produk apa saja yang tersedia?",
                        "Tampilkan produk termurah",
                    ],
                )

            shown = filtered[:5]
            lines = ["Berikut produk yang sesuai dengan kriteria Anda:\n"]
            for p in shown:
                stock_lbl = f"Tersedia ({p.stock})" if p.stock > 0 else "Habis"
                lines.append(
                    f"- **{p.name}** ({p.category}) — **{format_idr(p.price)}** · Stok: {stock_lbl}"
                )
            self._sessions.update(
                session_id,
                last_product_id=shown[0].id,
                last_product_ids=[p.id for p in shown],
                last_intent="price_filter",
            )
            return ChatResponse(
                session_id=session_id,
                reply="\n".join(lines),
                citations=[self._to_citation(p) for p in shown],
                confidence=0.88,
                suggested_followups=[
                    f"Detail spesifikasi {shown[0].name}",
                    f"Varian warna {shown[0].name}",
                ],
            )

        # Handle explicit comparison queries
        if any(kw in raw_lower for kw in ("banding", "komparasi", "vs", "perbedaan", "beda")):
            return self._handle_comparison(product_scores, session_id)

        best_product, best_prod_score = (
            product_scores[0] if product_scores else (None, 0.0)
        )
        best_faq, best_faq_score = faq_scores[0] if faq_scores else (None, 0.0)

        # Multi-turn follow-up resolution:
        # If user asks about price/stock/specs/warranty/variants without naming a new product,
        # and there is an active product in session context, apply it.
        has_followup_pronoun = any(t in FOLLOWUP_PRONOUNS for t in raw_tokens)
        if (
            ctx.last_product_id
            and (attrs or has_followup_pronoun)
            and best_prod_score < 0.45
            and (best_faq_score < 0.55 or has_followup_pronoun)
        ):
            # Avoid hijacking pure policy questions like "bagaimana cara klaim garansi?"
            policy_cues = ("cara", "kebijakan", "prosedur", "syarat", "klaim")
            if not (attrs == {"warranty"} and any(c in raw_lower for c in policy_cues)):
                ctx_product = self._products_by_id.get(ctx.last_product_id)
                if ctx_product is not None:
                    reply = self._format_product_answer(ctx_product, attrs)
                    self._sessions.update(
                        session_id,
                        last_product_id=ctx_product.id,
                        last_category=ctx_product.category,
                        last_intent="product_followup",
                    )
                    return ChatResponse(
                        session_id=session_id,
                        reply=reply,
                        citations=[self._to_citation(ctx_product)],
                        confidence=0.85,
                        suggested_followups=[
                            f"Apa saja spesifikasi {ctx_product.name}?",
                            f"Bagaimana garansi {ctx_product.name}?",
                            "Bagaimana kebijakan pengiriman?",
                        ],
                    )

        # Decide between Product vs FAQ vs Fallback
        top_score = max(best_prod_score, best_faq_score)
        if top_score < self.CONFIDENCE_THRESHOLD:
            return self._fallback_response(session_id)

        # If user asks about a category directly (e.g., "ada laptop apa saja?", "audio")
        # Only list the category when no single product inside that category clearly dominates.
        matched_category_products = [
            p for p in self._kb.products if p.category.lower() in raw_lower
        ]
        cat_ids = {p.id for p in matched_category_products}
        cat_scores = [s for p, s in product_scores if p.id in cat_ids]
        dominant_product_in_cat = (
            len(cat_scores) >= 2 and (cat_scores[0] - cat_scores[1]) >= 0.25
        )
        if (
            matched_category_products
            and len(matched_category_products) > 1
            and not dominant_product_in_cat
            and best_prod_score < 1.0
            and not any(p.name.lower() in raw_lower for p in matched_category_products)
        ):
            cat_name = matched_category_products[0].category
            lines = [f"Berikut produk kategori **{cat_name}** yang tersedia:\n"]
            for p in matched_category_products:
                stock_lbl = f"Tersedia ({p.stock} unit)" if p.stock > 0 else "Habis"
                lines.append(
                    f"- **{p.name}** — **{format_idr(p.price)}** · {stock_lbl}"
                )
            self._sessions.update(
                session_id,
                last_product_id=matched_category_products[0].id,
                last_category=cat_name,
                last_intent="category_list",
            )
            return ChatResponse(
                session_id=session_id,
                reply="\n".join(lines),
                citations=[self._to_citation(p) for p in matched_category_products[:4]],
                confidence=0.9,
                suggested_followups=[
                    f"Spesifikasi {matched_category_products[0].name}",
                    f"Bandingkan {matched_category_products[0].name} dan {matched_category_products[1].name}",
                ],
            )

        # Compare Product vs FAQ score (slightly favor FAQ if policy cue words exist)
        policy_cue = any(
            w in raw_lower
            for w in (
                "cara",
                "kebijakan",
                "prosedur",
                "syarat",
                "ongkir",
                "pembayaran",
                "bayar",
                "retur",
                "refund",
                "resi",
                "lacak",
                "jam operasional",
                "hubungi",
            )
        )
        effective_faq_score = best_faq_score + (0.25 if policy_cue else 0.0)

        if best_faq is not None and effective_faq_score >= best_prod_score:
            related_faqs = [
                f for f, s in faq_scores[:2] if s >= self.CONFIDENCE_THRESHOLD
            ]
            reply_parts = [f"**{best_faq.question}**\n\n{best_faq.answer}"]
            if len(related_faqs) > 1 and related_faqs[1].id != best_faq.id and faq_scores[1][1] >= 0.45:
                second = related_faqs[1]
                reply_parts.append(f"\n---\n**Info Terkait ({second.category})**: {second.answer}")

            self._sessions.update(session_id, last_intent="faq")
            return ChatResponse(
                session_id=session_id,
                reply="\n".join(reply_parts),
                faq_citations=[self._to_faq_citation(f) for f in related_faqs],
                confidence=min(round(effective_faq_score, 2), 1.0),
                suggested_followups=[
                    "Produk apa saja yang tersedia?",
                    "Bagaimana cara menghubungi CS?",
                ],
            )

        assert best_product is not None
        reply = self._format_product_answer(best_product, attrs)

        # Attach secondary close match if also strong
        citations = [self._to_citation(best_product)]
        for p, s in product_scores[1:3]:
            if s >= 0.45 and p.id != best_product.id:
                citations.append(self._to_citation(p))

        self._sessions.update(
            session_id,
            last_product_id=best_product.id,
            last_product_ids=[c.id for c in citations],
            last_category=best_product.category,
            last_intent="product_detail",
        )

        return ChatResponse(
            session_id=session_id,
            reply=reply,
            citations=citations,
            confidence=min(round(best_prod_score, 2), 1.0),
            suggested_followups=[
                f"Apakah {best_product.name} masih ada stok?",
                f"Bagaimana garansi {best_product.name}?",
                f"Pilihan varian {best_product.name}",
            ],
        )
