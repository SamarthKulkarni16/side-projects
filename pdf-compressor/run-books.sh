#!/usr/bin/env bash
cd /home/ubuntu/Downloads
for f in "econmics 22" "Foundation Course In Restructuring Sem 2"; do
  echo "== $f"
  /home/ubuntu/.local/bin/shrinkpdf "$f.pdf" || { echo "FAILED $f"; continue; }
  /home/ubuntu/.local/bin/rclone copy "$f-200mb.pdf" "gdrive:Compressed PDFs" --tpslimit 1 --drive-chunk-size 64M --retries 10 --retries-sleep 90s && echo "UPLOADED $f" || echo "UPLOAD_FAILED $f"
done
/home/ubuntu/.local/bin/rclone lsl "gdrive:Compressed PDFs"
echo ALLDONE
