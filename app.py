import os
import json
import difflib
from flask import Flask, request, jsonify, send_from_directory
import openai

# ----- Config -----
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if OPENAI_API_KEY:
    openai.api_key = OPENAI_API_KEY

else:
    print("Warning: OPENAI_API_KEY not set. The server will reply from FAQ only when a match exists.")

# ----- App -----
app = Flask(__name__, static_folder='static', static_url_path='')

# Load FAQ once
with open('faq.json', 'r', encoding='utf-8') as f:
    FAQS = json.load(f)

def find_faq_answer(user_question, threshold=0.6):
    """Return (answer, score) if a FAQ matches above threshold, else (None, score)."""
    q = user_question.lower().strip()
    best = None
    best_score = 0.0
    for item in FAQS:
        faq_q = item.get('question', '').lower()
        # similarity ratio
        score = difflib.SequenceMatcher(None, q, faq_q).ratio()
        # give high score for substring matches
        if q in faq_q or faq_q in q:
            score = max(score, 0.95)
        if score > best_score:
            best_score = score
            best = item
    if best and best_score >= threshold:
        return best.get('answer'), best_score
    return None, best_score

@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

@app.route('/chat', methods=['POST'])
def chat():
    data = request.get_json(force=True)
    user_message = data.get('message', '').strip()
    if not user_message:
        return jsonify({'reply': "Please type something so I can help."})

    # 1) Check FAQ fallback
    faq_answer, score = find_faq_answer(user_message, threshold=0.6)
    if faq_answer:
        return jsonify({'reply': faq_answer, 'source': 'faq', 'score': score})

    # 2) If OpenAI key present -> ask GPT
    if OPENAI_API_KEY:
        system_prompt = (
            "You are a concise Smart Campus Assistant. Answer queries about schedules, "
            "facilities, dining, library services, and administrative procedures. "
            "If you cannot answer, say where to find authoritative info (portal/contact)."
        )
        try:
            resp = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message}
                ],
                max_tokens=400,
                temperature=0.2
            )
            reply = resp['choices'][0]['message']['content'].strip()
            return jsonify({'reply': reply, 'source': 'gpt'})
        except Exception as e:
            # If API error, show fallback message
            return jsonify({'reply': f"Sorry, AI service error: {str(e)}", 'source': 'error'})

    # 3) No API key and no FAQ match
    return jsonify({
        'reply': "I don't have an internet AI key configured. I couldn't find an FAQ match either. "
                 "Add an OPENAI_API_KEY environment variable to enable AI responses, or expand the FAQ.",
        'source': 'offline'
    })

if __name__ == '_main_':
    app.run(debug=True, port=5000)