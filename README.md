# hxwl-61203

Python FastAPI后端：独立书店手写推荐卡片。

## Port

61203

## Run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 61203 --reload
```

## API

- `GET /health`
- `POST /books`
- `GET /books`
- `POST /books/{book_id}/cards`
- `GET /cards`
- `PATCH /cards/{card_id}/display`
