# Scale helper

Lets a tablet or phone use a weighing scale that is plugged into a PC.

1. In the POS: Store Settings → Scale → Connection **"Scale helper"** → Save → **Make helper token** (shown once).
2. On the PC with the scale: install Python 3 and `pip install pyserial`.
3. Find the port: `python scale_helper.py --list`
4. Start it: `python scale_helper.py --server http://127.0.0.1:8001 --token <token> --port COM3`
   (use the PC's own address if the POS server runs on another computer.)
5. Open the POS on the tablet: the weight appears. Keep the helper window open while billing.

Try it without a scale: add `--simulate` instead of `--port`.
The port settings (baud rate…) are the ones saved in Store Settings → Scale. The token can be replaced any time; the old one stops working.
