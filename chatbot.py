"""Prompt-writing assistant and translation. Uses an LLM when a key is set, else a built-in guide."""
import os, re, json
import requests

def llm_json(system, messages):
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if not key or key.startswith("paste_"):
        return None
    try:
        from openai import OpenAI
        client = OpenAI(api_key=key, base_url=os.getenv("OPENAI_BASE_URL") or None, timeout=30)
        res = client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL") or "gpt-4o-mini",
            messages=[{"role": "system", "content": system}] + messages,
            response_format={"type": "json_object"})
        return json.loads(res.choices[0].message.content)
    except Exception as exc:
        print("LLM error:", exc)
        return None

# Only words that are not normal English words, so one match is enough
HINGLISH = set("""hai hain tha thi hoga hogi hona hoon mujhe muje muzhe mera meri mere apna apne apni aapne aapka aapki hum tum aap
chahiye chaiye chahie banana banani banwana banake banao karna karni karo karke karenge kar kara karwa dunga dungi denge dijiye dena
ke ka ki ko se aur ya nahi nhi kya koi kuch bhi liye jisme wala wali sake sakte aake aandar andar tak maan abhi baad pehle
sab cheeze cheeje paisa mahina hafte hafta din kaam porvide lo lena raha rahi rahe
ahe aahe pahije mala majha maazya aani ik kama saathi nako kara dya kadhi paryant""".split())
FAILED = "Translation unavailable, original text kept"

def leftovers(text):
    """How many non-English words are still in the text."""
    words = re.findall(r"[a-z']+", text.lower())
    other_script = sum(c.isalpha() and not c.isascii() for c in text)
    return sum(w in HINGLISH for w in words) + other_script

def needs_translation(text):
    return leftovers(text) > 0

def google(text, source):
    res = requests.get("https://translate.googleapis.com/translate_a/single",
                       params={"client": "gtx", "sl": source, "tl": "en", "dt": "t", "q": text}, timeout=10)
    res.raise_for_status()
    return "".join(part[0] for part in res.json()[0] if part[0]).strip()

def mymemory(text, source):
    if len(text) > 500:
        raise ValueError("Too long for MyMemory")
    data = requests.get("https://api.mymemory.translated.net/get",
                        params={"q": text, "langpair": f"{source}|en"}, timeout=10).json()
    if str(data.get("responseStatus")) != "200":
        raise ValueError("MyMemory failed")
    return data["responseData"]["translatedText"].strip()

def translate_line(value, indic):
    """Try each tool in turn until one gives clean English. Returns (text, ok)."""
    best = value
    for tool, source in ((google, "auto"), (google, indic), (mymemory, indic)):
        try:
            result = tool(value, source)
        except Exception as exc:
            print(f"{tool.__name__} failed:", exc)
            continue
        if not result or result.lower() == value.lower():
            continue
        if leftovers(result) == 0:
            return result, True
        if leftovers(result) < leftovers(best):
            best = result
    return best, False

def translate(text):
    """Return (english_text, status). Never raises."""
    raw = (text or "").strip()
    if not raw:
        return "", "No description provided"
    if not needs_translation(raw):
        return raw, "Already in English"
    data = llm_json('Rewrite the user text (Hindi, Marathi, Hinglish, mixed or any language) fully in clear, simple English. '
                    'Keep every detail, label and line break, add nothing. Reply as JSON {"translation": "..."}',
                    [{"role": "user", "content": raw}])
    if data and data.get("translation"):
        return data["translation"].strip(), "Translated with AI"
    marathi = re.search(r"\b(ahe|aahe|pahije|mala|majha|maazya|aani)\b|आहे|पाहिजे", raw.lower())
    out, failed = [], False
    for line in raw.splitlines():
        label, sep, value = line.partition(": ")
        if not sep:
            label, value = "", line
        if needs_translation(value):
            value, ok = translate_line(value, "mr" if marathi else "hi")
            failed = failed or not ok
        out.append(label + sep + value)
    return "\n".join(out), FAILED if failed else "Translated to English"

LABELS = ["Problem to solve", "Target users", "Main features", "Pages or screens", "Design style",
          "Content and images", "Budget", "Deadline", "Done when"]
# Order: greeting/first question, then one question per label, then "ready"
TEXT = {
"English": ["Great! Tell me your idea in a line or two.",
 "What should people be able to do there? What problem will it solve for you?",
 "Who will use it? For example students, local customers or your staff.",
 "Which 3 to 5 things must work? For example search, booking, payment or chat.",
 "Which pages do you want? Not sure? Just type skip.",
 "Any website or app whose look you like? Any favourite colours?",
 "Who will give the text, photos and logo?",
 "What is your budget in rupees?",
 "By when do you need it?",
 "Last one: what must work for you to say it is complete?",
 "Your request is ready. Check it, change anything you like, then use it."],
"Hindi": ["बढ़िया! अपना आइडिया एक-दो लाइन में बताइए।",
 "लोग इस पर क्या कर पाएँ? इससे आपकी कौन सी परेशानी हल होगी?",
 "इसे कौन इस्तेमाल करेगा? जैसे स्टूडेंट, आस-पास के ग्राहक या आपका स्टाफ।",
 "कौन सी 3 से 5 चीज़ें ज़रूर चलनी चाहिए? जैसे सर्च, बुकिंग, पेमेंट या चैट।",
 "आपको कौन से पेज चाहिए? पता नहीं हो तो skip लिखिए।",
 "कोई वेबसाइट या ऐप जिसका लुक आपको पसंद है? कोई खास रंग?",
 "लिखा हुआ कंटेंट, फोटो और लोगो कौन देगा?",
 "आपका बजट कितने रुपये का है?",
 "आपको यह कब तक चाहिए?",
 "आखिरी सवाल: क्या-क्या चलने पर आप काम पूरा मानेंगे?",
 "आपकी रिक्वेस्ट तैयार है। देख लीजिए, कुछ बदलना हो तो बदलिए, फिर इस्तेमाल कीजिए।"],
"Marathi": ["छान! तुमची कल्पना एक-दोन ओळीत सांगा.",
 "लोकांना त्यावर काय करता आलं पाहिजे? यामुळे तुमची कोणती अडचण सुटेल?",
 "हे कोण वापरणार? उदा. विद्यार्थी, जवळपासचे ग्राहक किंवा तुमचे कर्मचारी.",
 "कोणत्या 3 ते 5 गोष्टी नक्की चालल्या पाहिजेत? उदा. सर्च, बुकिंग, पेमेंट किंवा चॅट.",
 "तुम्हाला कोणती पेजेस हवीत? माहीत नसेल तर skip लिहा.",
 "एखादी वेबसाइट किंवा ॲप आवडते का? कोणते रंग हवेत?",
 "मजकूर, फोटो आणि लोगो कोण देणार?",
 "तुमचं बजेट किती रुपये आहे?",
 "तुम्हाला हे कधीपर्यंत हवं आहे?",
 "शेवटचा प्रश्न: काय काय चाललं की काम पूर्ण झालं म्हणाल?",
 "तुमची रिक्वेस्ट तयार आहे. तपासा, हवं ते बदला आणि मग वापरा."],
"Hinglish": ["Badhiya! Apna idea ek-do line mein batao.",
 "Log us par kya kar paayein? Isse aapki kaunsi problem solve hogi?",
 "Ise kaun use karega? Jaise students, aas-paas ke customers ya aapka staff.",
 "Kaunsi 3 se 5 cheezein zaroor chalni chahiye? Jaise search, booking, payment ya chat.",
 "Kaunse pages chahiye? Pata nahi to skip likh do.",
 "Koi website ya app jiska look pasand hai? Koi favourite colour?",
 "Text, photos aur logo kaun dega?",
 "Aapka budget kitne rupaye hai?",
 "Aapko ye kab tak chahiye?",
 "Last sawal: kya-kya chalne par aap kaam complete maanoge?",
 "Aapki request ready hai. Check karo, kuch badalna ho to badlo, phir use karo."]}

SYSTEM = """You help a non-technical client of a freelancing site write a clear project request.
Ask exactly ONE short, friendly question per turn in {lang}, in everyday words with an example, based on what
they already said. Cover goal, users, features, design, content, budget, deadline and acceptance criteria.
Never repeat or ask what is already answered. Never invent details. After at most 8 questions, or when asked
to finish, write the final prompt in simple English only, one "Label: value" line per known point.
Reply as JSON: {{"reply": "...", "prompt": null or "final prompt"}}"""

def chat(messages, project_type, lang="English", finish=False):
    lang = lang if lang in TEXT else "English"
    text = TEXT[lang]
    msgs = [{"role": m["role"], "content": str(m.get("content", ""))[:1500]}
            for m in messages[-30:] if m.get("role") in ("user", "assistant")]
    if not msgs:
        return {"reply": text[0], "prompt": None}
    system = SYSTEM.format(lang=lang) + f"\nProject type: {project_type}." + ("\nFinish now." if finish else "")
    data = llm_json(system, msgs)
    if data and data.get("reply"):
        return {"reply": data["reply"], "prompt": data.get("prompt")}
    answers = [m["content"] for m in msgs if m["role"] == "user"]
    if len(answers) <= len(LABELS) and not finish:
        return {"reply": text[len(answers)], "prompt": None}
    skip = ("skip", "no", "not sure", "pata nahi", "idk")
    lines = ["Idea: " + answers[0]] + [f"{label}: {a}" for label, a in zip(LABELS, answers[1:])
                                       if a.strip().lower() not in skip]
    lines = [" ".join(line.split()) for line in lines]
    english, status = translate("\n".join(lines))
    reply = text[-1]
    if status == FAILED:
        reply += " (Some lines could not be translated to English. Please edit them below.)"
    kind = project_type.lower() if project_type != "Other" else "software project"
    return {"reply": reply, "prompt": f"Project: {kind}\n{english}"}
