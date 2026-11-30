# PDF Splitter (VM)

Open a PDF like a normal reader, type page ranges at the bottom, press **Split PDF**.
Pages you don't cover become their own PDF automatically (200 pages, range 1–120 → PDFs 1–120 and 121–200).

- `+ Add range` adds more ranges; `✂ Split after page N` on any page fills a range for you.
- Output: download links + a zip in the browser, and a copy in `output/<date>_<name>/` on the VM.

Start: double-click **PDF Splitter** on the VM desktop, or run `./start.sh` → http://127.0.0.1:8790
Needs: `python3 -m venv /home/ubuntu/venvs/pdfsplit && /home/ubuntu/venvs/pdfsplit/bin/pip install flask pypdf`
