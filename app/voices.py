from dataclasses import dataclass


ARABIC_SAMPLE = "مرحبًا بكم في كوساي ستوديو. اليوم نروي حكايةً جديدة."
TUNISIAN_SAMPLE = "عسلامة! أنا فلفول من تفدليكة. يلا نلعبو مع بعضنا!"
CATALOG_STYLES = {
    "natural": ("طبيعي", 1.0, 0.0, 1.0, 0.18),
    "calm": ("هادئ", 0.92, -0.6, 0.80, 0.24),
    "bright": ("حيوي", 1.08, 0.85, 1.20, 0.13),
    "firm": ("حازم", 0.98, -0.9, 1.08, 0.18),
}
TINY_STYLES = tuple(CATALOG_STYLES)
PIPER_STYLES = ("natural", "calm", "bright")
FELFOUL_STYLES = (*TINY_STYLES, "happy", "surprise", "excited")
CATALOG_STYLES.update({
    "happy": ("فرح", 1.02, 0.25, 1.12, 0.11),
    "surprise": ("مفاجأة", 1.01, 0.18, 1.17, 0.13),
    "excited": ("حماس", 1.10, 0.30, 1.19, 0.08),
})


@dataclass(frozen=True)
class Voice:
    id: str
    name: str
    label: str
    note: str
    gender: str
    group: str
    speaker: int | None = None  # Tiny-Voca speaker, or Piper multi-speaker id
    model: str = "arabic"
    pitch: float = 0
    speed: float = 1
    expression: float = 1
    modified: bool = False
    example: str = ARABIC_SAMPLE

    @property
    def styles(self):
        if self.id == "felfoul":
            return FELFOUL_STYLES
        return TINY_STYLES if self.model == "arabic" else PIPER_STYLES

    def public(self):
        return {
            "id": self.id, "name": self.name, "label": self.label, "note": self.note,
            "gender": self.gender, "group": self.group, "modified": self.modified,
            "locale": {"ar": "ar", "tn": "ar-TN", "fr": "fr-FR", "en": "en-US"}[self.group],
            "model": {
                "arabic": "tiny-voca-arabic-v2.1", "clartts": "ar_JO-clartts-medium",
                "felfoul": "tiny-voca-neural-levantine-code-switching",
                "french": "fr_FR-siwis-medium", "english": "en_US-ljspeech-medium",
                "en_joe": "en_US-joe-medium", "en_john": "en_US-john-medium", "en_kristin": "en_US-kristin-medium",
                "en_kathleen": "en_US-kathleen-medium", "fr_upmc": "fr_FR-upmc-medium", "fr_mls": "fr_FR-mls-medium",
            }[self.model],
            "dialect_approximation": self.group == "tn",
            "styles": [{"id": style, "name": CATALOG_STYLES[style][0]} for style in self.styles],
            "style_note": (
                "الفرح والمفاجأة والحماس تغيّر الإيقاع والتنغيم مع بقاء طابع فلفول."
                if self.id == "felfoul" else "النبرة تضبط سرعة الإلقاء وتنغيمه وطبقته."
                if self.model == "arabic" else "النبرة تضبط سرعة الكلام والطبقة والوقفات."
            ),
            "example": self.example,
        }


VOICES = (
    Voice("adam", "آدم · محادثة", "رجالي · فصحى", "صوت مستقل من Tiny-Voca للمحادثات.", "male", "ar", 1),
    Voice("salim", "سليم · أخبار", "رجالي · فصحى", "صوت مستقل من Tiny-Voca للأخبار.", "male", "ar", 3),
    Voice("anas", "أنس · سرد", "رجالي · فصحى", "صوت مستقل من Tiny-Voca للسرد.", "male", "ar", 5),
    Voice("rayen", "ريان · إعلان", "رجالي · فصحى", "صوت مستقل من Tiny-Voca للإعلانات.", "male", "ar", 7),
    Voice("hakim", "حكيم · قراءة", "رجالي · فصحى كلاسيكية", "صوت Piper مستقل من ClArTTS. ترخيص CC BY 4.0 مع النَّسب.", "male", "ar",
          model="clartts"),
    Voice("nour", "نور · محادثة", "نسائي · فصحى", "صوت مستقل من Tiny-Voca للمحادثات.", "female", "ar", 0),
    Voice("lina", "لينا · أخبار", "نسائي · فصحى", "صوت مستقل من Tiny-Voca للأخبار.", "female", "ar", 2),
    Voice("mariam", "مريم · سرد", "نسائي · فصحى", "صوت مستقل من Tiny-Voca للسرد.", "female", "ar", 4),
    Voice("yasmine", "ياسمين · إعلان", "نسائي · فصحى", "صوت مستقل من Tiny-Voca للإعلانات.", "female", "ar", 6),
    Voice("felfoul", "فلفول · تفدليكة", "ولد كرتوني · دارجة تونسية تقريبية", "صوت ولد اصطناعي خفيف ورقيق، مع إيقاع مرح ونبرات للفرح والمفاجأة والحماس.", "character", "tn", 0,
          model="felfoul", pitch=10.35, speed=0.98, expression=1.10, modified=True, example=TUNISIAN_SAMPLE),
    Voice("siwis", "Siwis · Français", "نسائي · الفرنسية", "صوت Piper الفرنسي. ترخيص CC BY 4.0 مع النَّسب.", "female", "fr",
          model="french", example="Bienvenue dans le studio vocal de Kosay Studio. Aujourd’hui, nous racontons une nouvelle histoire."),
    Voice("ljspeech", "LJ Speech · English", "نسائي · الإنجليزية", "صوت Piper بالإنجليزية الأمريكية من بيانات الملك العام.", "female", "en",
          model="english", example="Welcome to Kosay Voice Studio. Let’s create a new voice-over."),
    Voice("joe", "Joe · English", "رجالي · الإنجليزية · محادثة", "صوت Piper (joe). ترخيص CC0.", "male", "en", model="en_joe", example="Welcome to Kosay Voice Studio. Let’s create a new voice-over."),
    Voice("john", "John · English", "رجالي · الإنجليزية · سرد", "صوت Piper (john). ملك عام.", "male", "en", model="en_john", example="Welcome to Kosay Voice Studio. Let’s create a new voice-over."),
    Voice("kristin", "Kristin · English", "نسائي · الإنجليزية · سرد", "صوت Piper (kristin). ملك عام.", "female", "en", model="en_kristin", example="Welcome to Kosay Voice Studio. Let’s create a new voice-over."),
    Voice("kathleen", "Kathleen · English", "نسائي · الإنجليزية · إعلان", "صوت Piper (kathleen). ترخيص CC0.", "female", "en", model="en_kathleen", example="Welcome to Kosay Voice Studio. Let’s create a new voice-over."),
    Voice("jessica", "Jessica · Français", "نسائي · الفرنسية · محادثة", "صوت Piper (UPMC Jessica). ترخيص CC BY-SA 4.0 مع النَّسب.", "female", "fr", 0, model="fr_upmc", example="Bienvenue dans le studio vocal de Kosay Studio. Aujourd’hui, nous racontons une nouvelle histoire."),
    Voice("pierre", "Pierre · Français", "رجالي · الفرنسية · سرد", "صوت Piper (UPMC Pierre). ترخيص CC BY-SA 4.0 مع النَّسب.", "male", "fr", 1, model="fr_upmc", example="Bienvenue dans le studio vocal de Kosay Studio. Aujourd’hui, nous racontons une nouvelle histoire."),
    Voice("mls_male", "Antoine · Français", "رجالي · الفرنسية · صوت عميق", "صوت Piper (MLS، المتحدث 84). ترخيص CC BY 4.0 مع النَّسب.", "male", "fr", 84, model="fr_mls", example="Bienvenue dans le studio vocal de Kosay Studio. Aujourd’hui, nous racontons une nouvelle histoire."),
    Voice("mls_female", "Camille · Français", "نسائي · الفرنسية · إعلان", "صوت Piper (MLS، المتحدثة 48). ترخيص CC BY 4.0 مع النَّسب.", "female", "fr", 48, model="fr_mls", example="Bienvenue dans le studio vocal de Kosay Studio. Aujourd’hui, nous racontons une nouvelle histoire."),
)
VOICE_BY_ID = {voice.id: voice for voice in VOICES}
