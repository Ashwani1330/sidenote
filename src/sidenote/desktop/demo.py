"""An offline example shared with the documentation and the trace script."""

EXAMPLE = "The cache key now includes the locale."
QUESTION = "What would break if we left it out?"
DEMO = """**The first visitor could pick the language for everyone.**

Imagine an English reader opens article 42 before a French reader does.

- The first request stores the English article under `article:42`.
- The next request hits that entry and returns English, even if the reader asked for French.

### Give each translation its own key

```python
def article_key(article_id, locale):
    return f"article:{article_id}:{locale}"
```

| Key | Heading |
| --- | --- |
| `article:42:en` | Hello |
| `article:42:fr` | Bonjour |

**Test it** by requesting both languages in each order. The second reader should always see their own language."""
