# Smart Bookstore (CSc 322)

Local desktop app: AI-enabled multimodal bookstore. Python + PySide6, text-file storage (no database), free local LLM via Ollama.

## Setup
```
pip install -r requirements.txt
ollama pull llama3.2
ollama serve
python -m smartbookstore
```
- Face login is YOLO-based: a YOLOv8 classifier (`smartbookstore/assets/yolov8n-cls.pt`) is trained on the face captures at registration (about 30 to 60 seconds), with an LBPH check against strangers. If `ultralytics` is missing or training fails it falls back to LBPH. Voice login uses MFCC features.
- Without Ollama running, RAG and catalog answers still work; the LLM fallback replies that the model is offline.
- Mac with python.org Python: run `Install Certificates.command` once, then `python -m smartbookstore.fetch_texts` to download the full book texts (needed for reading, quote search and read-aloud). Covers are bundled in `smartbookstore/assets/covers/`.
- First launch seeds 34 books and shows "Create super user": enroll the owner's face and/or voice.

## User types
| Type | Can do |
|---|---|
| VS visitor | browse, search, top-3 popular, chat (general/store) |
| RC customer | + cart, checkout, balance, fund requests, read and listen to bought books (My books), name-that-quote search, comments/ratings, personal top-3, chat (account) |
| VC VIP | + 10% discount, chat (savings) |
| SU super user | add books, taboo words, approve or reject fund requests, reopen accounts, book lists, finance chat/report |

## Rules implemented
- Start balance $15; customers request funds (max $500, one pending) and the SU approves; checkout over balance cancels the order, fines $1; negative balance suspends until SU deposits a positive amount.
- VIP after more than 3 purchases or more than $200 spent.
- Ratings 1-5, buyers weighted x2; no-order list (3+ ratings, avg < 2), to-order list (3+ ratings, avg > 4).
- Taboo words masked with `*`; more than 3 blocks the comment and gives the author 1 warning; RC with more than 2 warnings suspended; VC demoted to RC.
- Chat: RAG first (reply says "Powered by Smart Bookstore RAG"), else Ollama (reply says "LLM"); permissions by role. Mood advisor: tell the chat how you feel ("I feel sad").
- Search by keyword and by picture (upload a cover image).
- A book can be bought once; owning it unlocks the reader (chapter list, listen from here, voice and speed) and the My books tab.
- Creative features: mood advisor, name that quote, read aloud.

## Data
All under `data/` (pipe-delimited `.txt`). Edit `data/kb/team.txt` with your real team info. RAG reads every `data/kb/*.txt`.

## Tuning (`smartbookstore/config.py`)
- Face: `FACE_BACKEND` (default `yolo`; env `BOOKSTORE_FACE_BACKEND=lbph` to turn YOLO off), `YOLO_EPOCHS`, `YOLO_MIN_CONFIDENCE`, `FACE_MAX_DISTANCE`.
- Voice: `VOICE_MIN_SIMILARITY`, `VOICE_MIN_MARGIN`.
- LLM: `OLLAMA_MODEL`, `OLLAMA_URL`.

## Tests
```
python -m unittest discover -s tests -t .
```
