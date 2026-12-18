import math

from ..schemas import Answers


def screening(
    hb: float,
    answers: Answers,
    weeks: int | None,
    yellow: bool = False,
    referral_cutoff: float | None = None,
) -> dict:
    """MatriNova referral tiers. None denotes the default maternal screen, 0 nonpregnant.

    referral_cutoff is the validated estimate below which the model asks for a CBC.
    It can only widen the referral tier, never narrow it or change the urgent tier.
    """
    if not math.isfinite(hb) or hb <= 0:
        raise ValueError("Invalid Hb estimate")
    urgent, cutoff = (8, 12) if weeks == 0 else (7, 11)
    if referral_cutoff is not None and not math.isfinite(referral_cutoff):
        raise ValueError("Invalid referral cutoff")
    refer = max(cutoff, referral_cutoff or cutoff)
    severity = "red" if hb < urgent else "yellow" if hb < refer else "green"
    flag = hb < 11 and any(answers.model_dump().values())
    labs = ["CBC"] if hb < refer else []
    follow_up = ""
    if flag:
        follow_up = "HbE / Thalassemia Screening Flag"
        labs.append("Hb Electrophoresis / HPLC")
        summary = "রক্তস্বল্পতার সম্ভাবনা · HbE / থ্যালাসেমিয়া স্ক্রিনিংয়ের সংকেত"
        action = "চিকিৎসকের পরামর্শে CBC ও Hb Electrophoresis / HPLC করুন। নিশ্চিত হওয়ার আগে আয়রনের মাত্রা বাড়াবেন না।"
    elif hb < 11:
        follow_up = "Suspected Iron-Deficiency Anemia (IDA)"
        summary = "রক্তস্বল্পতার সম্ভাবনা · আয়রনের ঘাটতির সন্দেহ (IDA)"
        care = "গর্ভকালীন পরিচর্যায় " if weeks != 0 else ""
        action = f"CBC পরীক্ষায় নিশ্চিত করুন। {care}আয়রন ও ফলিক অ্যাসিড সম্পর্কে স্বাস্থ্যকর্মীর পরামর্শ নিন।"
    elif hb < cutoff:
        summary = "রক্তস্বল্পতার সম্ভাবনা"
        action = "চিকিৎসকের পরামর্শে CBC পরীক্ষায় নিশ্চিত করুন।"
    elif hb < refer:
        summary = "সীমার কাছাকাছি · রক্তস্বল্পতা বাদ দেওয়া যাচ্ছে না"
        action = "ছবির অনুমান নিশ্চিত নয়। চিকিৎসকের পরামর্শে CBC পরীক্ষায় নিশ্চিত করুন।"
    else:
        summary = "স্ক্রিনিংয়ে স্বাভাবিক স্তর"
        action = "এই অনুমানে গুরুতর রক্তস্বল্পতাও বাদ পড়তে পারে। চিকিৎসকের পরামর্শে CBC করুন ও নিয়মিত স্বাস্থ্য পরীক্ষা চালিয়ে যান।"
    if severity == "red":
        action = "এখনই জরুরি চিকিৎসা নিন। " + action
    if yellow:
        action += " চোখের সাদা অংশ হলদে দেখাচ্ছে। চিকিৎসকের মূল্যায়ন নিন।"
    return {
        "severity": severity,
        "summary": "গবেষণামূলক অনুমান · " + summary,
        "action": action,
        "labs": labs,
        "metrics": {
            "ida_thal_flag": flag,
            "screening_flag": follow_up,
            "possible_icterus": yellow,
            "urgent_cutoff": urgent,
            "anemia_cutoff": cutoff,
            "referral_cutoff": refer,
            "pregnancy_weeks": weeks if weeks is not None else "unspecified",
        },
    }
