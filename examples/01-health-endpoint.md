# Task: add a health endpoint

```console
$ gagent "Add a /health endpoint to my Flask app"
→ list_files {'path': '.', 'pattern': '*.py'}
→ read_file {'path': 'app.py'}
→ replace_in_file {'path': 'app.py', 'find': "app = Flask(__name__)", 'replace': "app = Flask(__name__)\n\n@app.get('/health')\ndef health():\n    return {'status': 'ok'}"}
→ run_command {'command': 'python -m pytest'}
✓ Added the Flask health endpoint; tests pass.
```
