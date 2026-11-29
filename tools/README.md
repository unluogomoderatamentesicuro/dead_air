# How the voices are made

`voci.py` holds the stories, `babele.py` the fragments of the infinite messages. `voci_libere.py` has them spoken by eSpeak NG, passes them through the radio, and writes `lib/voci`, `lib/babel` and `lib/scene.lua`:

    brew install espeak-ng        # or: apt install espeak-ng
    pip3 install numpy scipy
    python3 tools/voci_libere.py lib

(`voci.py` and `babele.py` run alone use the system voices of a Mac instead. Those are licensed for personal, non-commercial use: do not redistribute what they produce.)
