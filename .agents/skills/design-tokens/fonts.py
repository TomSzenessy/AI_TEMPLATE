"""Self-hosted open fonts for theme.py's type voices: pinned files, checked by hash. Standard library only.

Latin subsets from Fontsource, all under the SIL Open Font License 1.1. The bytes are verified before
they are written, so a changed file on the CDN is refused rather than shipped.
"""

import hashlib
import http.client
import urllib.request
from pathlib import Path

HOST = "https://cdn.jsdelivr.net/npm/"
# family: (package@version, file, weights, sha256) per file
FONTS = {
    "Hanken Grotesk": [("@fontsource-variable/hanken-grotesk@5.3.1", "hanken-grotesk-latin-wght-normal", "100 900",
                        "e9201eddf1d41d0b62253295d869ce3cf65768f7102b797f02c7f8c876b4a9d5")],
    "Source Sans 3": [("@fontsource-variable/source-sans-3@5.3.2", "source-sans-3-latin-wght-normal", "200 900",
                       "19143dca075972bc84e3fd9eab7416dd40cc565dccb2435a044bdfabe060c7d5")],
    "Figtree": [("@fontsource-variable/figtree@5.3.1", "figtree-latin-wght-normal", "300 900",
                 "4ba7d3d096695818fe0686be4f1e82c6b05134e18a22260336130335027462dd")],
    "Newsreader": [("@fontsource-variable/newsreader@5.3.1", "newsreader-latin-opsz-normal", "200 800",
                    "6e4f2958c3a7c4a80acde4e5a679abe7e01bc1e30b92be3c7a8b696ef401d101")],
    "Literata": [("@fontsource-variable/literata@5.3.1", "literata-latin-wght-normal", "200 900",
                  "9adbeac5b167fe5ad6c49d9e29aa0c76e2f1bb3b46bf4ebf12a9eca7d3525384")],
    "Nunito": [("@fontsource-variable/nunito@5.3.1", "nunito-latin-wght-normal", "200 1000",
                "ba344451eab25b217a165363b1982048a5e5830a0daf36577973955a04cac793")],
    "Zilla Slab": [("@fontsource/zilla-slab@5.3.1", "zilla-slab-latin-600-normal", "600",
                    "fd78ed94061d91a141bf6be05559398e21a3d8aab8f7e21594d434573fcf3305")],
    "Barlow Condensed": [("@fontsource/barlow-condensed@5.3.1", "barlow-condensed-latin-700-normal", "700",
                          "3787a5a419171630e6890cfa47c4da067474d005cd0ff8dc11ec090fdc3ee2b8")],
    "Barlow": [("@fontsource/barlow@5.3.1", "barlow-latin-400-normal", "400",
                "b0a8ad37ac45f5fb22ced461576db72e44e295107aad7a9c8a7a4bad728fd03b"),
               ("@fontsource/barlow@5.3.1", "barlow-latin-600-normal", "600",
                "4b52ddd4836b592df0e4832b8286956883cdc651b015126bdd18f184b7f90cc3")],
}


def chosen(tokens):
    """Families the tokens lead with that this file can supply."""
    first = (stack.split(",")[0].strip().strip("'\"") for stack in tokens["font"].values())
    return [family for family in dict.fromkeys(first) if family in FONTS]


def fetch(folder, tokens, opener=urllib.request.urlopen):
    """Download missing files into <folder>/fonts. Returns the problems; none is fatal, the fallbacks still show."""
    problems = []
    for family in chosen(tokens):
        for package, name, _, digest in FONTS[family]:
            target = Path(folder) / "fonts" / f"{name}.woff2"
            if target.exists():
                continue
            try:
                with opener(f"{HOST}{package}/files/{name}.woff2", timeout=20) as reply:
                    data = reply.read(2_000_000)
            except (OSError, http.client.HTTPException) as error:
                problems.append(f"{family}: {error}")
                continue
            if hashlib.sha256(data).hexdigest() != digest:
                problems.append(f"{family}: the file does not match its pinned hash; not written")
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    return problems


def faces(folder, tokens):
    """@font-face rules for the files that are really there."""
    return "".join(
        f"@font-face {{ font-family: '{family}'; font-weight: {weights}; font-display: swap; "
        f"src: url(fonts/{name}.woff2) format('woff2'); }}\n"
        for family in chosen(tokens) for _, name, weights, _ in FONTS[family]
        if (Path(folder) / "fonts" / f"{name}.woff2").exists())
