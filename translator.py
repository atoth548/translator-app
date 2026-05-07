import streamlit as st
import requests
import json
import csv
import os
from datetime import datetime

# ─── Helper: MyMemory API ───────────────────────────────────────────────
def translate(text, source_lang, target_lang):
    url = "https://api.mymemory.translated.net/get"
    params = {"q": text, "langpair": f"{source_lang}|{target_lang}"}
    response = requests.get(url, params=params)
    result = response.json()
    return result["responseData"]["translatedText"]

# ─── Helper: Simple similarity score ───────────────────────────────────
def similarity_score(original, back_translated):
    original_words = set(original.lower().split())
    back_words = set(back_translated.lower().split())
    if not original_words:
        return 0
    common = original_words.intersection(back_words)
    return round(len(common) / len(original_words) * 100)

# ─── Helper: Apply termbase to text ────────────────────────────────────
def apply_termbase(text, termbase, source_lang, target_lang):
    for entry in termbase:
        if entry["source_lang"] == source_lang and entry["target_lang"] == target_lang:
            text = text.replace(entry["source_term"], entry["target_term"])
    return text

# ─── Helper: Check translation memory ──────────────────────────────────
def check_translation_memory(text, source_lang, target_lang, tm):
    for entry in tm:
        if (entry["source_lang"] == source_lang and
            entry["target_lang"] == target_lang and
            entry["source_text"].strip().lower() == text.strip().lower()):
            return entry["translated_text"]
    return None

# ─── Helper: Save to translation memory ────────────────────────────────
def save_to_translation_memory(source_text, translated_text, source_lang, target_lang, tm):
    tm.append({
        "source_lang": source_lang,
        "target_lang": target_lang,
        "source_text": source_text,
        "translated_text": translated_text,
        "date": datetime.now().strftime("%Y-%m-%d %H:%M")
    })
    return tm

# ─── Session state init ─────────────────────────────────────────────────
if "termbase" not in st.session_state:
    st.session_state.termbase = []
if "translation_memory" not in st.session_state:
    st.session_state.translation_memory = []
if "translations" not in st.session_state:
    st.session_state.translations = {}
if "source_text" not in st.session_state:
    st.session_state.source_text = ""
if "source_lang" not in st.session_state:
    st.session_state.source_lang = "en"

lang_names = {"en": "English", "de": "German", "it": "Italian"}
target_options = {
    "en": ["de", "it"],
    "de": ["en", "it"],
    "it": ["en", "de"]
}

# ─── App Title ──────────────────────────────────────────────────────────
st.title("🌍 Professional Translator")
st.markdown("Translation with Termbase, Translation Memory & Quality Check")

# ─── Tabs ───────────────────────────────────────────────────────────────
tab1, tab2, tab3 = st.tabs(["📝 Translate", "📚 Termbase", "🧠 Translation Memory"])

# ════════════════════════════════════════════════════════════════════════
# TAB 1 — TRANSLATE
# ════════════════════════════════════════════════════════════════════════
with tab1:
    source_lang = st.selectbox(
        "Source language:",
        options=["en", "de", "it"],
        format_func=lambda x: lang_names[x]
    )

    text = st.text_area("Paste your text here:", height=200)

    if st.button("🔵 Translate"):
        if text.strip() == "":
            st.warning("Please enter some text first!")
        else:
            st.session_state.source_text = text
            st.session_state.source_lang = source_lang
            st.session_state.translations = {}

            targets = target_options[source_lang]
            for target in targets:
                with st.spinner(f"Translating to {lang_names[target]}..."):
                    # Check translation memory first
                    tm_result = check_translation_memory(
                        text, source_lang, target,
                        st.session_state.translation_memory
                    )
                    if tm_result:
                        st.session_state.translations[target] = tm_result
                        st.info(f"✅ Found in Translation Memory for {lang_names[target]}!")
                    else:
                        # Apply termbase before translating
                        modified_text = apply_termbase(
                            text, st.session_state.termbase, source_lang, target
                        )
                        translation = translate(modified_text, source_lang, target)
                        st.session_state.translations[target] = translation
                        # Save to translation memory
                        st.session_state.translation_memory = save_to_translation_memory(
                            text, translation, source_lang, target,
                            st.session_state.translation_memory
                        )

    # Show translations
    if st.session_state.translations:
        st.divider()
        for lang, translation in st.session_state.translations.items():
            st.subheader(f"🌐 {lang_names[lang]} Translation:")
            st.write(translation)

        st.divider()

        # Back Translation button
        if st.button("🔄 Back Translation Quality Check"):
            for lang, translation in st.session_state.translations.items():
                with st.spinner(f"Back translating from {lang_names[lang]}..."):
                    back = translate(
                        translation, lang,
                        st.session_state.source_lang
                    )
                    score = similarity_score(
                        st.session_state.source_text, back
                    )

                col1, col2 = st.columns(2)
                with col1:
                    st.markdown(f"**Original ({lang_names[st.session_state.source_lang]}):**")
                    st.write(st.session_state.source_text)
                with col2:
                    st.markdown(f"**Back translated from {lang_names[lang]}:**")
                    st.write(back)

                if score >= 70:
                    st.success(f"✅ Quality Score: {score}% — Good translation!")
                elif score >= 40:
                    st.warning(f"⚠️ Quality Score: {score}% — Review recommended")
                else:
                    st.error(f"❌ Quality Score: {score}% — Poor translation, please review")
                st.divider()

# ════════════════════════════════════════════════════════════════════════
# TAB 2 — TERMBASE
# ════════════════════════════════════════════════════════════════════════
with tab2:
    st.header("📚 Termbase — Brand Glossary")
    st.markdown("Add approved terms to ensure consistent translations")

    # Upload termbase file
    st.subheader("Upload Termbase File")
    uploaded_tb = st.file_uploader(
        "Upload a CSV termbase (columns: source_lang, source_term, target_lang, target_term)",
        type=["csv"],
        key="tb_upload"
    )
    if uploaded_tb:
        content = uploaded_tb.read().decode("utf-8").splitlines()
        reader = csv.DictReader(content)
        imported = list(reader)
        st.session_state.termbase.extend(imported)
        st.success(f"✅ Imported {len(imported)} terms!")

    st.divider()

    # Add term manually
    st.subheader("Add Term Manually")
    col1, col2 = st.columns(2)
    with col1:
        tb_source_lang = st.selectbox("Source language", ["en", "de", "it"],
                                       format_func=lambda x: lang_names[x], key="tb_sl")
        tb_source_term = st.text_input("Source term (e.g. secure)")
    with col2:
        tb_target_lang = st.selectbox("Target language", ["de", "it", "en"],
                                       format_func=lambda x: lang_names[x], key="tb_tl")
        tb_target_term = st.text_input("Approved translation (e.g. sicher)")

    if st.button("➕ Add Term"):
        if tb_source_term and tb_target_term:
            st.session_state.termbase.append({
                "source_lang": tb_source_lang,
                "source_term": tb_source_term,
                "target_lang": tb_target_lang,
                "target_term": tb_target_term
            })
            st.success(f"✅ Added: {tb_source_term} → {tb_target_term}")

    st.divider()

    # Show current termbase
    if st.session_state.termbase:
        st.subheader("Current Termbase")
        st.table(st.session_state.termbase)

        # Download termbase
        tb_csv = "source_lang,source_term,target_lang,target_term\n"
        for entry in st.session_state.termbase:
            tb_csv += f"{entry['source_lang']},{entry['source_term']},{entry['target_lang']},{entry['target_term']}\n"
        st.download_button(
            "⬇️ Download Termbase as CSV",
            tb_csv,
            file_name="termbase.csv",
            mime="text/csv"
        )
    else:
        st.info("No terms added yet.")

# ════════════════════════════════════════════════════════════════════════
# TAB 3 — TRANSLATION MEMORY
# ════════════════════════════════════════════════════════════════════════
with tab3:
    st.header("🧠 Translation Memory")
    st.markdown("Previously translated content is reused automatically")

    # Upload translation memory
    st.subheader("Upload Translation Memory File")
    uploaded_tm = st.file_uploader(
        "Upload a CSV translation memory (columns: source_lang, target_lang, source_text, translated_text, date)",
        type=["csv"],
        key="tm_upload"
    )
    if uploaded_tm:
        content = uploaded_tm.read().decode("utf-8").splitlines()
        reader = csv.DictReader(content)
        imported_tm = list(reader)
        st.session_state.translation_memory.extend(imported_tm)
        st.success(f"✅ Imported {len(imported_tm)} translation memory entries!")

    st.divider()

    # Show translation memory
    if st.session_state.translation_memory:
        st.subheader("Saved Translations")
        st.table(st.session_state.translation_memory)

        # Download translation memory
        tm_csv = "source_lang,target_lang,source_text,translated_text,date\n"
        for entry in st.session_state.translation_memory:
            tm_csv += f"{entry['source_lang']},{entry['target_lang']},{entry['source_text']},{entry['translated_text']},{entry['date']}\n"
        st.download_button(
            "⬇️ Download Translation Memory as CSV",
            tm_csv,
            file_name="translation_memory.csv",
            mime="text/csv"
        )

        if st.button("🗑️ Clear Translation Memory"):
            st.session_state.translation_memory = []
            st.success("Translation memory cleared!")
    else:
        st.info("No translations saved yet. Start translating to build your memory!")