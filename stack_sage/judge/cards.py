"""
Card data for the judge: exact Oracle text and official rulings.

Lookup order for a name:
  1. in-memory / JSON file cache (data/card_cache.json, refreshed after 7 days)
  2. Scryfall /cards/named (exact, then fuzzy)
Rulings come from Scryfall's rulings endpoint (the official Gatherer rulings
plus Scryfall's notes) and are cached with the card.

Scryfall requires a descriptive User-Agent and an Accept header on every
request and asks for at most ~10 requests/second; both are enforced here.
"""
from __future__ import annotations

import asyncio
import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import httpx

SCRYFALL = "https://api.scryfall.com"
HEADERS = {"User-Agent": "StackSage/0.2 (MTG rules judge; class project)", "Accept": "application/json"}
CACHE_TTL_S = 7 * 24 * 3600
MIN_INTERVAL_S = 0.2  # Scryfall asks for <=10 req/s; stay well under it

_lock = asyncio.Lock()
_last_request = 0.0


@dataclass
class Face:
    name: str
    mana_cost: str
    type_line: str
    oracle_text: str
    power: str | None = None
    toughness: str | None = None
    loyalty: str | None = None
    defense: str | None = None


@dataclass
class CardInfo:
    name: str
    layout: str
    mana_cost: str
    mana_value: float
    type_line: str
    oracle_text: str
    colors: list[str]
    color_identity: list[str]
    keywords: list[str]
    power: str | None = None
    toughness: str | None = None
    loyalty: str | None = None
    defense: str | None = None
    faces: list[Face] = field(default_factory=list)
    rulings: list[dict] = field(default_factory=list)
    legalities: dict = field(default_factory=dict)
    image: str | None = None
    scryfall_uri: str | None = None
    fetched_at: float = 0.0

    def to_prompt(self, max_rulings: int = 12) -> str:
        lines = [f"Card: {self.name}"]
        if self.faces and self.layout not in ("normal", "leveler", "saga", "class", "case"):
            lines[0] += f"  [layout: {self.layout}]"
            for f in self.faces:
                lines.append(f"  Face: {f.name} {f.mana_cost}".rstrip())
                lines.append(f"    Type: {f.type_line}")
                if f.oracle_text:
                    lines.append("    Text: " + f.oracle_text.replace("\n", " / "))
                pt = _pt(f.power, f.toughness, f.loyalty, f.defense)
                if pt:
                    lines.append(f"    {pt}")
        else:
            if self.mana_cost:
                lines.append(f"  Mana cost: {self.mana_cost} (mana value {self.mana_value:g})")
            else:
                lines.append(f"  Mana value: {self.mana_value:g}")
            lines.append(f"  Type: {self.type_line}")
            if self.oracle_text:
                lines.append("  Oracle text: " + self.oracle_text.replace("\n", " / "))
            pt = _pt(self.power, self.toughness, self.loyalty, self.defense)
            if pt:
                lines.append(f"  {pt}")
        if self.rulings:
            lines.append("  Official rulings:")
            for r in self.rulings[:max_rulings]:
                lines.append(f"   - ({r.get('published_at', '')}) {r.get('comment', '').strip()}")
        return "\n".join(lines)


def _pt(p, t, loyalty, defense) -> str:
    if p is not None and t is not None:
        return f"Power/toughness: {p}/{t}"
    if loyalty is not None:
        return f"Loyalty: {loyalty}"
    if defense is not None:
        return f"Defense: {defense}"
    return ""


def _parse(data: dict) -> CardInfo:
    faces = [
        Face(
            name=f.get("name", ""),
            mana_cost=f.get("mana_cost", ""),
            type_line=f.get("type_line", ""),
            oracle_text=f.get("oracle_text", ""),
            power=f.get("power"),
            toughness=f.get("toughness"),
            loyalty=f.get("loyalty"),
            defense=f.get("defense"),
        )
        for f in data.get("card_faces") or []
    ]
    oracle = data.get("oracle_text")
    if oracle is None and faces:
        oracle = "\n//\n".join(f.oracle_text for f in faces)
    image = (data.get("image_uris") or {}).get("normal")
    if image is None and data.get("card_faces"):
        image = ((data["card_faces"][0] or {}).get("image_uris") or {}).get("normal")
    return CardInfo(
        name=data["name"],
        layout=data.get("layout", "normal"),
        mana_cost=data.get("mana_cost") or (" // ".join(f.mana_cost for f in faces if f.mana_cost) if faces else ""),
        mana_value=float(data.get("cmc") or 0),
        type_line=data.get("type_line", ""),
        oracle_text=oracle or "",
        colors=data.get("colors") or [],
        color_identity=data.get("color_identity") or [],
        keywords=data.get("keywords") or [],
        power=data.get("power"),
        toughness=data.get("toughness"),
        loyalty=data.get("loyalty"),
        defense=data.get("defense"),
        faces=faces,
        legalities=data.get("legalities") or {},
        image=image,
        scryfall_uri=data.get("scryfall_uri"),
    )


class CardStore:
    """Name -> CardInfo with a JSON file cache shared across processes."""

    def __init__(self, cache_path: str | Path = "data/card_cache.json", offline: bool = False):
        self.cache_path = Path(cache_path)
        self.offline = offline
        self._mem: dict[str, CardInfo] = {}
        self._aliases: dict[str, str] = {}  # lowercased query -> canonical name
        self._load()

    # ── cache ─────────────────────────────────────────────────────────────
    def _load(self) -> None:
        if not self.cache_path.exists():
            return
        try:
            raw = json.loads(self.cache_path.read_text())
        except Exception:
            return
        for name, d in raw.get("cards", {}).items():
            faces = [Face(**f) for f in d.pop("faces", [])]
            self._mem[name] = CardInfo(**d, faces=faces)
        self._aliases = raw.get("aliases", {})

    def save(self) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        data = {"cards": {n: asdict(c) for n, c in sorted(self._mem.items())}, "aliases": self._aliases}
        tmp = self.cache_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1))
        tmp.replace(self.cache_path)

    def cached(self, name: str) -> CardInfo | None:
        key = name.strip().lower()
        canonical = self._aliases.get(key)
        if canonical and canonical in self._mem:
            return self._mem[canonical]
        for n, c in self._mem.items():
            if n.lower() == key or any(f.name.lower() == key for f in c.faces):
                return c
        return None

    # ── network ───────────────────────────────────────────────────────────
    async def _get(self, client: httpx.AsyncClient, url: str, params: dict | None = None) -> httpx.Response:
        """GET with Scryfall's required headers, request spacing, and backoff on HTTP 429."""
        global _last_request
        for attempt in range(5):
            async with _lock:
                wait = MIN_INTERVAL_S - (time.monotonic() - _last_request)
                if wait > 0:
                    await asyncio.sleep(wait)
                _last_request = time.monotonic()
            r = await client.get(url, params=params, headers=HEADERS, timeout=20)
            if r.status_code != 429:
                return r
            retry_after = float(r.headers.get("Retry-After") or 0) or 1.0 * (attempt + 1)
            await asyncio.sleep(min(retry_after, 10))
        return r

    async def get(self, name: str, client: httpx.AsyncClient | None = None) -> CardInfo | None:
        hit = self.cached(name)
        if hit and (self.offline or time.time() - hit.fetched_at < CACHE_TTL_S):
            return hit
        if self.offline:
            return None
        own = client is None
        client = client or httpx.AsyncClient()
        try:
            card = None
            for mode in ("exact", "fuzzy"):
                r = await self._get(client, f"{SCRYFALL}/cards/named", {mode: name})
                if r.status_code == 200:
                    card_json = r.json()
                    card = _parse(card_json)
                    rr = await self._get(client, f"{SCRYFALL}/cards/{card_json['id']}/rulings")
                    if rr.status_code == 200:
                        card.rulings = [
                            {"published_at": x.get("published_at", ""), "comment": x.get("comment", ""), "source": x.get("source", "")}
                            for x in rr.json().get("data", [])
                        ]
                    break
            if card is None:
                return hit  # stale cache beats nothing
            card.fetched_at = time.time()
            self._mem[card.name] = card
            self._aliases[name.strip().lower()] = card.name
            return card
        except httpx.HTTPError:
            return hit
        finally:
            if own:
                await client.aclose()

    async def get_many(self, names: list[str]) -> dict[str, CardInfo | None]:
        out: dict[str, CardInfo | None] = {}
        async with httpx.AsyncClient() as client:
            for n in dict.fromkeys(names):
                out[n] = await self.get(n, client)
        return out


_store: CardStore | None = None


def get_store() -> CardStore:
    global _store
    if _store is None:
        _store = CardStore()
    return _store
