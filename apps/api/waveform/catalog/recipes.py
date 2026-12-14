"""Original procedural compositions: no downloaded recordings or copyrighted songs."""
import hashlib
import json
from dataclasses import asdict, dataclass
from uuid import NAMESPACE_URL, uuid5

from waveform.recommend.embedding import VERSION

PIPELINE_VERSION = "waveform-synthesis-hls-v1"


@dataclass(frozen=True)
class Recipe:
    slug: str
    title: str
    bpm: int
    valence: float
    energy: float
    root_hz: float
    musical_key: str
    genre: str
    mood: str
    colors: tuple[str, str]
    minor: bool = False
    duration: int = 24

    @property
    def id(self):
        return uuid5(NAMESPACE_URL, f"waveform/originals/{self.slug}")

    @property
    def version(self):
        payload = json.dumps({"recipe": asdict(self), "pipeline": PIPELINE_VERSION, "embedding": VERSION}, sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()[:20]

    @property
    def job_id(self):
        return uuid5(self.id, self.version)

    @property
    def prefix(self):
        return f"catalog/{self.id}/{self.version}/"

    @property
    def description(self):
        return f"{self.title}. Original {self.genre} music. {self.mood}. {self.bpm} BPM. Energy {self.energy:.1f}, positivity {self.valence:.1f}. Synthesizer chords, soft texture, instrumental."


RECIPES = (
    Recipe("still-water", "Still Water", 60, .65, .15, 130.81, "C major", "Ambient", "calming peaceful meditation gentle rest", ("#163b5c", "#3bcbba")),
    Recipe("after-the-rain", "After the Rain", 68, .42, .22, 146.83, "D minor", "Downtempo", "rainy midnight reflective soothing", ("#22244e", "#919bd4"), True),
    Recipe("blue-hour", "Blue Hour", 74, .35, .28, 164.81, "E minor", "Ambient", "quiet night thoughtful melancholy", ("#171e55", "#4d85c3"), True),
    Recipe("slow-bloom", "Slow Bloom", 82, .78, .35, 174.61, "F major", "Chillwave", "warm optimistic relaxed morning", ("#3a3150", "#efb7b0")),
    Recipe("paper-lanterns", "Paper Lanterns", 88, .64, .43, 196.00, "G major", "Lo-fi", "cozy focused study gentle work", ("#47353c", "#dba968")),
    Recipe("distant-lights", "Distant Lights", 96, .48, .48, 220.00, "A minor", "Electronica", "rainy city drive steady focus", ("#1f3656", "#58bcd2"), True),
    Recipe("open-sky", "Open Sky", 104, .88, .58, 130.81, "C major", "Chillwave", "happy uplifting daytime walking", ("#215968", "#bde7bd")),
    Recipe("golden-motion", "Golden Motion", 112, .92, .68, 146.83, "D major", "Electronic", "joyful positive movement sunny energy", ("#70484b", "#f1c16c")),
    Recipe("neon-current", "Neon Current", 120, .76, .77, 164.81, "E major", "Synthwave", "upbeat dance bright evening momentum", ("#512f7a", "#ed6ab5")),
    Recipe("night-runner", "Night Runner", 128, .30, .85, 174.61, "F minor", "Electronica", "intense night running restless determined", ("#422348", "#d46686"), True),
    Recipe("pulse-forward", "Pulse Forward", 136, .83, .94, 196.00, "G major", "Electronic", "gym workout energetic confident motivation", ("#a24b30", "#f3c66b")),
    Recipe("violet-storm", "Violet Storm", 144, .20, .96, 220.00, "A minor", "Synthwave", "powerful tense energetic release fast workout", ("#362358", "#e75f77"), True),
)
BY_SLUG = {recipe.slug: recipe for recipe in RECIPES}
