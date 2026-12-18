"""An offline example shared with the documentation and the trace script."""

EXAMPLE = "The cache key now includes the locale."
QUESTION = "What would break if we left it out?"
DEMO = """**The first reader would choose the language for everyone.**

Suppose an English reader opens article 42 first.

- The first request stores the English article under `article:42`.
- A French reader gets the same entry and sees the English version.

### Give each translation its own key

```python
def article_key(article_id, locale):
    return f"article:{article_id}:{locale}"
```

| Key | Heading |
| --- | --- |
| `article:42:en` | Hello |
| `article:42:fr` | Bonjour |

**Test it** in both orders. Each reader should get the language they requested."""
