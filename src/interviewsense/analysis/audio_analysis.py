import re
from collections import Counter

_COMMON_STOPWORDS = frozenset({
    "the", "a", "an", "and", "or", "but", "is", "are", "was", "were", "be",
    "been", "being", "have", "has", "had", "do", "does", "did", "to", "of",
    "in", "on", "at", "for", "with", "by", "from", "as", "into", "about",
    "that", "this", "these", "those", "it", "its", "i", "me", "my", "mine",
    "we", "us", "our", "ours", "you", "your", "yours", "they", "them",
    "their", "he", "she", "his", "her", "him", "so", "if", "then", "than",
    "not", "no", "can", "could", "will", "would", "should", "may", "might",
    "very", "also", "just", "more", "most", "some", "any", "all", "one",
    "two", "when", "where", "which", "who", "what", "how", "why", "there",
    "here", "up", "out", "over", "back", "get", "got", "make", "made",
    "like", "um", "uh", "well", "am", "im", "ive", "dont", "didnt", "thats",
    "youre", "theyre", "were", "hes", "shes", "its", "very", "much", "many",
})

_DISCOURSE_PHRASES = frozenset({
    "i think", "i mean", "i feel", "i guess", "i believe", "you know",
    "kind of", "sort of", "so basically", "in order", "at the end",
    "i was like", "i am like", "to be honest", "as well as",
})


def detect_repetitions(text):
    """
    Detect unnecessary word/phrase repetitions, stuttering-like adjacent repeats,
    and repeated sentence openings from an actual spoken transcript.

    Distinguishes ordinary grammatical stopword usage from meaningful repetition.
    """
    empty_result = {
        "repeated_words": {},
        "repeated_phrases": {},
        "consecutive_repetitions": [],
        "repeated_openings": {},
        "total_repetitions": 0,
        "feedback": [],
    }
    if not text or not str(text).strip():
        return empty_result

    raw_text = str(text)
    lower_text = raw_text.lower()
    tokens = re.findall(r"[a-z0-9]+(?:'[a-z]+)?", lower_text)
    if len(tokens) < 2:
        return empty_result

    # 1. Consecutive / stuttering-like repetitions (word or 2-3 word phrase)
    consecutive_counts = Counter()
    # Adjacent identical phrases (length 3, then 2) and single words
    # Use regex on cleaned text preserving punctuation separators like commas/dashes
    for phrase_len in (3, 2):
        i = 0
        while i + phrase_len * 2 <= len(tokens):
            p1 = tokens[i:i + phrase_len]
            p2 = tokens[i + phrase_len:i + phrase_len * 2]
            if p1 == p2:
                phrase_str = " ".join(p1)
                consecutive_counts[phrase_str] += 1
                i += phrase_len * 2
            else:
                i += 1

    for i in range(len(tokens) - 1):
        w = tokens[i]
        if w == tokens[i + 1] and len(w) >= 2:
            # Avoid double-counting if already captured as part of a 2-word repeat like "i i" inside phrase
            consecutive_counts[w] += 1

    # Also detect comma/hyphen separated identical single words ("actually, actually")
    for m in re.finditer(r"\b([a-z']{2,})\s*(?:[,;\-—]+\s*)\1\b", lower_text):
        word = m.group(1)
        if word not in consecutive_counts:
            consecutive_counts[word] += 1

    consecutive_repetitions = [
        {"token": tok, "count": cnt}
        for tok, cnt in consecutive_counts.most_common(6)
    ]

    # 2. Meaningful non-stopword repeated single words (count >= 3)
    word_counts = Counter(
        w for w in tokens
        if len(w) >= 3 and w not in _COMMON_STOPWORDS and not w.isdigit()
    )
    repeated_words = {
        w: c for w, c in word_counts.most_common(8) if c >= 3
    }

    # 3. Repeated 2- and 3-word phrases (count >= 3, skipping pure-stopword noise unless discourse phrase)
    repeated_phrases = {}
    for n in (2, 3):
        phrase_counts = Counter()
        for i in range(len(tokens) - n + 1):
            gram = tokens[i:i + n]
            phrase = " ".join(gram)
            has_content = any(w not in _COMMON_STOPWORDS and len(w) >= 3 for w in gram)
            if has_content or phrase in _DISCOURSE_PHRASES:
                phrase_counts[phrase] += 1
        for phrase, cnt in phrase_counts.most_common(6):
            if cnt >= 3 and phrase not in repeated_phrases:
                repeated_phrases[phrase] = cnt

    # Remove 2-word sub-phrases completely contained with identical count in a flagged 3-word phrase
    to_drop = set()
    three_word = {p: c for p, c in repeated_phrases.items() if len(p.split()) == 3}
    for p2, c2 in repeated_phrases.items():
        if len(p2.split()) == 2:
            if any(p2 in p3 and c2 <= c3 for p3, c3 in three_word.items()):
                to_drop.add(p2)
    for p in to_drop:
        repeated_phrases.pop(p, None)

    # 4. Repeated sentence openings (sentences >= 4 words, opener repeated >= 2 times across >= 3 sentences)
    sentences = [s.strip() for s in re.split(r"[.!?]+", raw_text) if len(re.findall(r"[a-zA-Z0-9']+", s)) >= 4]
    repeated_openings = {}
    if len(sentences) >= 3:
        opener_counts = Counter()
        for s in sentences:
            s_toks = re.findall(r"[a-z0-9]+(?:'[a-z]+)?", s.lower())
            if len(s_toks) >= 2:
                opener = " ".join(s_toks[:2])
                if opener not in ("in the", "of the", "on the", "at the", "to the", "for the", "and the"):
                    opener_counts[opener] += 1
        for op, cnt in opener_counts.most_common(4):
            if cnt >= 2:
                repeated_openings[op] = cnt

    # 5. Personalized, concrete feedback messages
    feedback = []
    for item in consecutive_repetitions[:2]:
        tok = item["token"]
        feedback.append(
            f"You repeated '{tok}' back-to-back in your response. "
            "Try pausing briefly instead of repeating words while gathering your thoughts."
        )
    for phrase, cnt in list(repeated_phrases.items())[:2]:
        feedback.append(
            f"You repeated the phrase '{phrase}' {cnt} times. "
            "Try using more varied expressions to make your answer sound clearer."
        )
    if not consecutive_repetitions and not repeated_phrases:
        for word, cnt in list(repeated_words.items())[:2]:
            feedback.append(
                f"You used the word '{word}' {cnt} times. "
                "Consider varying your wording for more concise, natural delivery."
            )
    elif repeated_words:
        top_w, top_c = next(iter(repeated_words.items()))
        if top_c >= 4 and not any(top_w in m for m in feedback):
            feedback.append(
                f"You repeated the word '{top_w}' {top_c} times throughout your response. "
                "Practise delivering your answer with more concise wording."
            )
    if repeated_openings:
        top_op, op_cnt = next(iter(repeated_openings.items()))
        feedback.append(
            f"Multiple sentences ({op_cnt}) started with '{top_op}'. "
            "Varying your sentence openings can improve overall flow."
        )

    total_repetitions = (
        sum(item["count"] for item in consecutive_repetitions)
        + sum(max(0, c - 2) for c in repeated_phrases.values())
        + sum(max(0, c - 2) for c in repeated_words.values())
    )

    return {
        "repeated_words": repeated_words,
        "repeated_phrases": repeated_phrases,
        "consecutive_repetitions": consecutive_repetitions,
        "repeated_openings": repeated_openings,
        "total_repetitions": total_repetitions,
        "feedback": feedback,
    }


def _classify_answer_length(word_count, duration):
    if word_count == 0:
        return "empty"
    if word_count < 5:
        return "too_short"
    if word_count < 18 or (duration >= 20 and word_count < duration * 0.7):
        return "brief"
    if word_count > max(160, duration * 3.1):
        return "long"
    return "balanced"


def _build_audio_feedback(wpm, speech_rate, word_count, duration, filler_count, filler_details, pauses, fluency_score, length_status, repetitions):
    notes = []
    if speech_rate == "Well-paced":
        notes.append(f"Speaking pace is appropriate ({wpm} WPM).")
    elif speech_rate == "Fast":
        notes.append(f"Speaking pace is fast ({wpm} WPM); slowing slightly can improve clarity.")
    elif speech_rate == "Slow":
        notes.append(f"Speaking pace is slow ({wpm} WPM); aim for a steady conversational rhythm (110-150 WPM).")

    if length_status == "too_short":
        notes.append(f"Answer is very short ({word_count} words in {round(duration)}s). Elaborate with a clear example.")
    elif length_status == "brief":
        notes.append(f"Answer is relatively brief ({word_count} words). Adding context or an outcome can strengthen it.")
    elif length_status == "long":
        notes.append(f"Answer is dense/long ({word_count} words in {round(duration)}s). Keep key points concise and structured.")

    if filler_count == 0:
        notes.append("No common filler words were detected in the transcript.")
    elif filler_count <= 2:
        notes.append(f"Low filler-word usage ({filler_count} detected).")
    else:
        top_fillers = ", ".join(f"'{f}' ({c})" for f, c in list(filler_details.items())[:3])
        notes.append(f"Frequent filler words detected: {filler_count} total ({top_fillers}).")

    if pauses > 2:
        notes.append(f"Speech pace suggests approximately {pauses} noticeable pause(s) based on word count over duration.")

    notes.extend(repetitions.get("feedback", []))

    if fluency_score >= 85 and not repetitions.get("feedback"):
        notes.append(f"Strong overall speech fluency indicator ({fluency_score}/100).")
    elif fluency_score < 60:
        notes.append("Responses could be more fluent and structured — practise pausing briefly before key points.")

    return notes


def analyze_audio_behavior(text, duration, audio_failed=False):
    """
    Analyzes actual transcribed text to evaluate speech fluency, filler words,
    pauses, speech rate, answer length, and unnecessary repetitions.
    Maintains 100% backward-compatibility with scoring.py and Mock HR Interview.
    """
    if text is None:
        text = ""

    original_text = text
    text_lower = text.lower().strip()
    duration = max(1.0, float(duration))
    empty_rep = {
        "repeated_words": {},
        "repeated_phrases": {},
        "consecutive_repetitions": [],
        "repeated_openings": {},
        "total_repetitions": 0,
        "feedback": [],
    }

    # --- Case 1: Audio pipeline FAILED (hardware / network / SR error) --------
    if audio_failed:
        return {
            "transcribed_text": "",
            "word_count": 0,
            "words_per_minute": 0.0,
            "speech_rate": "Unavailable",
            "duration_seconds": round(duration, 1),
            "answer_length_status": "unavailable",
            "filler_words": 0,
            "filler_details": {},
            "pauses": 0,
            "fluency_score": 0,
            "meaningful": False,
            "audio_available": False,
            "repetitions": empty_rep,
            "audio_feedback": ["Audio capture or transcription was unavailable for this question."],
        }

    # --- Case 2: Genuine silence / no speech detected ------------------------
    if not text_lower or text_lower in ("no speech detected.", "no speech detected"):
        return {
            "transcribed_text": "No speech detected.",
            "word_count": 0,
            "words_per_minute": 0.0,
            "speech_rate": "None",
            "duration_seconds": round(duration, 1),
            "answer_length_status": "empty",
            "filler_words": 0,
            "filler_details": {},
            "pauses": 0,
            "fluency_score": 0,
            "meaningful": False,
            "audio_available": True,
            "repetitions": empty_rep,
            "audio_feedback": ["No speech was detected during the recording window."],
        }

    words = re.findall(r'\b[\w\+\#\./\-]+\b', text_lower)
    word_count = len(words)

    fillers = [
        'um', 'uh', 'like', 'you know', 'basically', 'actually',
        'literally', 'sort of', 'kind of',
    ]

    filler_count = 0
    filler_details = {}
    for filler in fillers:
        cnt = len(re.findall(r'\b' + re.escape(filler) + r'\b', text_lower))
        if cnt > 0:
            filler_details[filler] = cnt
            filler_count += cnt

    wpm = round((word_count / duration) * 60, 1)

    if wpm < 60:
        speech_rate = "Slow"
    elif wpm <= 165:
        speech_rate = "Well-paced"
    else:
        speech_rate = "Fast"

    # Estimate pauses from expected conversational word rate (~2.2 words/sec)
    expected_words = duration * 2.2
    pauses = 0
    if word_count < (expected_words * 0.5):
        pauses = int((expected_words - word_count) / 2.2 / 2)

    meaningful = word_count >= 5
    length_status = _classify_answer_length(word_count, duration)
    repetitions = detect_repetitions(original_text)

    # Calculate fluency out of 100 (backward-compatible base + mild cap for clear repetition)
    base_fluency = 100
    rep_penalty = min(15, repetitions["total_repetitions"] * 2) if meaningful else 0
    fluency_score = base_fluency - (filler_count * 5) - (pauses * 5) - rep_penalty

    if not meaningful:
        fluency_score -= 30

    fluency_score = max(0, min(100, int(fluency_score)))

    audio_feedback = _build_audio_feedback(
        wpm=wpm,
        speech_rate=speech_rate,
        word_count=word_count,
        duration=duration,
        filler_count=filler_count,
        filler_details=filler_details,
        pauses=pauses,
        fluency_score=fluency_score,
        length_status=length_status,
        repetitions=repetitions,
    )

    return {
        "transcribed_text": original_text,
        "word_count": word_count,
        "words_per_minute": wpm,
        "speech_rate": speech_rate,
        "duration_seconds": round(duration, 1),
        "answer_length_status": length_status,
        "filler_words": filler_count,
        "filler_details": filler_details,
        "pauses": pauses,
        "fluency_score": fluency_score,
        "meaningful": meaningful,
        "audio_available": True,
        "repetitions": repetitions,
        "audio_feedback": audio_feedback,
    }
