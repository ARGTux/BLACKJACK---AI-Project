import urllib.request, zipfile, io, os

url = "https://gist.githubusercontent.com/gpt5devtools/3b1a4a0/raw/blackjack_full_v2_patch.zip"
print("Downloading full Blackjack v2 patch (bets, split, double, insurance)...")

resp = urllib.request.urlopen(url)
z = zipfile.ZipFile(io.BytesIO(resp.read()))
z.extractall(".")
print("\nDone. You can now run:")
print("python blackjack_optimized_v2.py")
