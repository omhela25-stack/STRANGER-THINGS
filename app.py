"""Hawkins Lore: an unofficial Stranger Things fan project (Streamlit).

Run:
    pip install streamlit ollama
    ollama pull qwen2.5:7b          # optional, falls back to built-in lore if Ollama is off
    streamlit run app.py
"""
import base64
import re
import time
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

OLLAMA_MODEL = "qwen2.5:7b"

# Music: uses kids.mp3 if you add your own copy next to app.py, otherwise the
# bundled original loop theme.wav.
HERE = Path(__file__).parent
_kids = next((p for p in HERE.iterdir() if p.name.lower() == "kids.mp3"), None)
if _kids:
    MUSIC_FILE, MUSIC_SPEED = _kids, 0.75   # 0.75 = slowed and deeper; 1.0 = normal
else:
    MUSIC_FILE, MUSIC_SPEED = HERE / "theme.wav", 1.0
MUSIC_VOLUME = 0.4

st.set_page_config(page_title="Hawkins Lore", page_icon="💡", layout="centered")

# ---------------------------------------------------------------- styling
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bodoni+Moda:wght@700;900&display=swap');
.stApp{background:radial-gradient(ellipse at 50% 20%,#2a0d14 0%,#0a0507 70%);color:#f3e6dc}
header[data-testid="stHeader"]{background:transparent}
.title{font-family:'Bodoni Moda',Georgia,serif;font-weight:900;letter-spacing:.06em;text-align:center;
 font-size:clamp(2.2rem,8vw,4.6rem);line-height:1;color:#ff2a3c;margin:.4em 0 .2em;
 text-shadow:0 0 12px rgba(255,42,60,.55),0 0 42px rgba(255,42,60,.55);animation:flick 7s infinite}
@keyframes flick{0%,4%,8%,100%{opacity:1}5%{opacity:.35}6%{opacity:.9}7%{opacity:.2}}
.sub{text-align:center;color:#a38f88;margin-bottom:1.2rem}
.wall{background:#1a0d10;border:1px solid #3a1a20;border-radius:6px;padding:16px 12px;margin-bottom:1rem}
.row{display:flex;justify-content:space-between;position:relative;padding-top:12px;margin-bottom:6px}
.row:before{content:"";position:absolute;left:0;right:0;top:6px;height:2px;background:#4a2a20}
.bulb{display:flex;flex-direction:column;align-items:center;gap:3px;width:11%;
 font-family:'Bodoni Moda',serif;font-weight:700;font-size:.8rem;color:#6d5148}
.bulb i{display:block;width:14px;height:18px;border-radius:50% 50% 45% 45%;background:#2a1a17;border:1px solid #3d2a25}
.bulb.lit{color:#f3e6dc}
.bulb.lit i{background:var(--c);border-color:var(--c);box-shadow:0 0 10px var(--c),0 0 22px var(--c)}
.fine{text-align:center;color:#a38f88;font-size:.78rem;margin-top:1.4rem}
div[data-testid="stTextInput"] input{background:#150a0d;color:#f3e6dc;border:1px solid #3a1a20}
.stButton>button,.stFormSubmitButton>button{background:#ff2a3c;color:#fff;border:0;
 box-shadow:0 0 18px rgba(255,42,60,.55)}
.stButton>button:hover,.stFormSubmitButton>button:hover{background:#ff4d5c;color:#fff}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

# ---------------------------------------------------------------- lore data
# Write/extend these in your own words. level = first season in which it is revealed.
LORE = [
    {"title": "Eleven", "level": 1, "keys": ["eleven", "el", "jane", "telekinesis", "powers"],
     "text": "Eleven is a young girl with telekinetic abilities who escaped Hawkins National Laboratory. "
             "Mike, Dustin and Lucas take her in, and she becomes central to the fight against the Upside Down."},
    {"title": "The Upside Down", "level": 1, "keys": ["upside", "down", "dimension", "spores", "vines"],
     "text": "The Upside Down is a dark, decaying dimension that mirrors Hawkins. It is covered in vines and "
             "drifting spores, and it is tied to the creatures that threaten the town."},
    {"title": "Hawkins National Laboratory", "level": 1, "keys": ["lab", "laboratory", "brenner", "experiments", "gate"],
     "text": "Hawkins National Laboratory is a secretive government facility outside town. Experiments there, "
             "led by Dr. Martin Brenner, opened the way to the Upside Down."},
    {"title": "The Mind Flayer", "level": 2, "keys": ["mind", "flayer", "shadow", "monster"],
     "text": "The Mind Flayer is a towering shadow entity from the Upside Down that controls others and works "
             "through the creatures it commands. It becomes the main threat from the second season onward."},
    {"title": "Dustin Henderson", "level": 1, "keys": ["dustin", "henderson", "cap", "hat"],
     "text": "Dustin Henderson is the loyal, quick-witted member of the group, known for his curiosity, his cap "
             "and his talent for science and problem-solving."},
    {"title": "Hawkins, Indiana", "level": 1, "keys": ["hawkins", "town", "indiana", "setting"],
     "text": "Hawkins is a small Indiana town in the 1980s. Its quiet streets sit right on top of the gateway "
             "to the Upside Down."},
]

SEASONS = {"Season 1": 1, "Seasons 1-2": 2, "Seasons 1-3": 3, "Seasons 1-4": 4, "Everything": 9}
SUGGESTIONS = ["Who is Eleven?", "What is the Upside Down?", "What is Hawkins Lab?", "Who is the Mind Flayer?"]


def retrieve(question: str, level: int, k: int = 3):
    """Naive keyword retrieval. Swap for embeddings + Chroma later."""
    words = set(re.findall(r"[a-z']+", question.lower()))
    scored = []
    for doc in LORE:
        score = len(words & set(doc["keys"]))
        if score:
            scored.append((score, doc))
    scored.sort(key=lambda s: -s[0])
    allowed = [d for _, d in scored if d["level"] <= level][:k]
    blocked = any(d["level"] > level for _, d in scored)
    return allowed, blocked


def ask_lore(question: str, level: int):
    """Return (answer, sources). Uses Ollama if available, else built-in lore."""
    docs, blocked = retrieve(question, level)
    if not docs:
        if blocked:
            return ("That touches on events past the season you picked. "
                    "Raise the spoiler level in the sidebar for the full answer."), []
        return ("That isn't in my lore files yet. Try a character, a place like Hawkins Lab, "
                "or the Upside Down."), []

    sources = [d["title"] for d in docs]
    context = "\n\n".join(f"[{d['title']}]\n{d['text']}" for d in docs)
    try:
        import ollama  # optional dependency

        reply = ollama.chat(
            model=OLLAMA_MODEL,
            options={"temperature": 0.2},
            messages=[
                {"role": "system", "content":
                    "You are a Stranger Things lore guide. Answer ONLY from the provided context, in 2-4 "
                    "sentences. If the answer is not in the context, say it isn't in the lore files."},
                {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"},
            ],
        )
        return reply["message"]["content"], sources
    except Exception:
        # Ollama not installed/running: fall back to the best retrieved passage
        return docs[0]["text"], sources


# ---------------------------------------------------------------- welcome wall
ROWS = ["ABCDEFGHI", "JKLMNOPQR", "STUVWXYZ"]
COLORS = ["#ffd23f", "#3fa7ff", "#ff4d6d", "#4ade80"]


def wall_html(lit: set[str]) -> str:
    rows = []
    for ri, row in enumerate(ROWS):
        bulbs = []
        for i, ch in enumerate(row):
            cls = "bulb lit" if ch in lit else "bulb"
            color = COLORS[(i + ri) % 4]
            bulbs.append(f'<div class="{cls}" style="--c:{color}"><i></i><span>{ch}</span></div>')
        rows.append(f'<div class="row">{"".join(bulbs)}</div>')
    return f'<div class="wall">{"".join(rows)}</div>'


def background_music():
    """Looping, slowed background track for the welcome page.

    Browsers block sound until the visitor interacts, so we try autoplay and
    fall back to a small play button.
    """
    # 1) A song attached through the page wins, 2) otherwise a file in the folder.
    if "music_bytes" in st.session_state:
        data, suffix, speed = st.session_state.music_bytes, st.session_state.music_ext, 0.75
    elif MUSIC_FILE.exists():
        data, suffix, speed = MUSIC_FILE.read_bytes(), MUSIC_FILE.suffix, MUSIC_SPEED
    else:
        data, suffix, speed = None, "", 1.0

    with st.expander("Attach music" if data is None else "Change music", expanded=data is None):
        up = st.file_uploader("Choose an MP3, WAV or OGG file", type=["mp3", "wav", "ogg"])
        if up is not None and st.session_state.get("music_name") != up.name:
            st.session_state.music_bytes = up.getvalue()
            st.session_state.music_ext = Path(up.name).suffix
            st.session_state.music_name = up.name
            st.rerun()
        if data is None:
            st.caption(f"Or copy Kids.mp3 (or theme.wav) into: {HERE.resolve()}")
    if data is None:
        return

    mime = {".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".wav": "audio/wav"}.get(suffix.lower(), "audio/mpeg")
    b64 = base64.b64encode(data).decode()
    components.html(f"""
    <button id="btn" style="background:#150a0d;color:#f3e6dc;border:1px solid #3a1a20;
      border-radius:6px;padding:6px 12px;cursor:pointer;font:14px sans-serif">Play music</button>
    <span id="msg" style="color:#ff8a94;font:13px sans-serif;margin-left:8px"></span>
    <script>
      const btn = document.getElementById('btn'), msg = document.getElementById('msg');
      // Decode the base64 into a Blob URL (more reliable than a huge data: URL)
      const bin = atob("{b64}");
      const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      const a = new Audio(URL.createObjectURL(new Blob([bytes], {{type: "{mime}"}})));
      a.loop = true;
      a.volume = {MUSIC_VOLUME};
      a.preservesPitch = false; a.mozPreservesPitch = false; a.webkitPreservesPitch = false;
      const setRate = () => {{ a.playbackRate = {speed}; }};
      setRate();
      a.addEventListener('error', () => {{
        msg.textContent = 'Cannot decode this file. Re-export it as a standard .mp3.';
      }});
      const sync = () => btn.textContent = a.paused ? 'Play music' : 'Pause music';
      btn.onclick = () => {{
        if (a.paused) {{ setRate(); a.play().catch(e => msg.textContent = 'Blocked: ' + e.message); }}
        else a.pause();
      }};
      a.onplay = a.onpause = sync;

      // Browsers only allow sound after a user gesture. So: try now, and if blocked,
      // start on the very first click, tap or key press anywhere on the page.
      const evts = ['pointerdown', 'keydown', 'touchstart'];
      const docs = [document];
      try {{ docs.push(window.parent.document); }} catch (e) {{}}
      const detach = () => docs.forEach(d => evts.forEach(ev => d.removeEventListener(ev, kick, true)));
      function kick() {{
        if (!a.paused) {{ detach(); return; }}
        setRate();
        a.play().then(detach).catch(() => {{}});
      }}
      docs.forEach(d => evts.forEach(ev => d.addEventListener(ev, kick, true)));
      a.play().then(detach).catch(() => sync());
    </script>
    """, height=48)


def welcome():
    background_music()
    st.markdown('<div class="title">BE BACK ON 31st Page </div>', unsafe_allow_html=True)
    st.markdown('<p class="sub">Ask anything about Hawkins, its heroes and the world beneath it. '
                'Spell your name on the wall to begin.</p>', unsafe_allow_html=True)
    wall = st.empty()
    wall.markdown(wall_html(set()), unsafe_allow_html=True)

    with st.form("name_form", clear_on_submit=False):
        name = st.text_input("Your name", max_chars=14, placeholder="Your name",
                             label_visibility="collapsed")
        go = st.form_submit_button("Enter the Upside Down", use_container_width=True)

    if go:
        letters = re.sub(r"[^A-Z]", "", name.upper())
        if not letters:
            st.error("Enter a name with at least one letter (A-Z).")
        else:
            for ch in letters:  # blink the name out letter by letter
                wall.markdown(wall_html({ch}), unsafe_allow_html=True)
                time.sleep(0.3)
            wall.markdown(wall_html(set()), unsafe_allow_html=True)
            st.session_state.name = name.strip()
            st.session_state.page = "chat"
            st.session_state.messages = [{
                "role": "assistant",
                "content": f"Welcome, {name.strip()}. I know the people, places and monsters of Hawkins. "
                           "Pick a question or ask your own. Set how much of the show you've seen in the "
                           "sidebar and I'll steer clear of spoilers.",
            }]
            st.rerun()

    st.markdown('<p class="fine">Unofficial fan project. Not affiliated with or endorsed by Netflix '
                'or the creators of the show.</p>', unsafe_allow_html=True)


# ---------------------------------------------------------------- chat page
def chat():
    with st.sidebar:
        st.markdown("### Hawkins Lore")
        st.write(f"Signed in as **{st.session_state.name}**")
        season = st.selectbox("I've watched", list(SEASONS), index=len(SEASONS) - 1)
        if st.button("Change name", use_container_width=True):
            for key in ("name", "messages", "pending"):
                st.session_state.pop(key, None)
            st.session_state.page = "welcome"
            st.rerun()
    level = SEASONS[season]

    st.markdown('<div class="title" style="font-size:2.2rem">HAWKINS LORE</div>', unsafe_allow_html=True)

    for m in st.session_state.messages:
        with st.chat_message(m["role"]):
            st.write(m["content"])
            if m.get("sources"):
                st.caption("Source: " + ", ".join(m["sources"]))

    if len(st.session_state.messages) == 1:
        cols = st.columns(2)
        for i, s in enumerate(SUGGESTIONS):
            if cols[i % 2].button(s, key=f"sug{i}", use_container_width=True):
                st.session_state.pending = s
                st.rerun()

    typed = st.chat_input("Ask about a character, place or monster")
    question = typed or st.session_state.pop("pending", None)
    if question:
        st.session_state.messages.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.write(question)
        with st.chat_message("assistant"):
            with st.spinner("Searching the lore files..."):
                answer, sources = ask_lore(question, level)
            st.write(answer)
            if sources:
                st.caption("Source: " + ", ".join(sources))
        st.session_state.messages.append({"role": "assistant", "content": answer, "sources": sources})


# ---------------------------------------------------------------- router
st.session_state.setdefault("page", "welcome")
if st.session_state.page == "chat" and st.session_state.get("name"):
    chat()
else:
    welcome()
