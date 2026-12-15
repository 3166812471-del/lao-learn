"""Find syllable boundaries in a multi-syllable clip by matching it (DTW) to the same voice's separate syllable clips."""
import numpy as np

np.seterr(all="ignore")  # Apple's BLAS raises spurious matmul warnings
from check_letter_audio import wav

SR, HOP = 16000, 80  # 5 ms


def load(path, sr=SR):
    raw = wav(path, sr); k = raw.index(b"data") + 8
    return (np.frombuffer(raw[k:k + (len(raw) - k) // 2 * 2], np.int16) / 32768.0).copy()


def trim(x):
    e = np.where(np.abs(x) > 0.012)[0]
    return (x[e[0]:e[-1] + 1], int(e[0])) if len(e) else (x, 0)


_bank = None
def feats(x):
    """Log-mel, level-normalised, plus its slope: 24+24 values every 5 ms."""
    global _bank
    if _bank is None:
        mel = lambda f: 2595 * np.log10(1 + f / 700)
        pts = 700 * (10 ** (np.linspace(mel(80), mel(7600), 26) / 2595) - 1) / (SR / 2) * 256
        _bank = np.array([np.interp(np.arange(257), [pts[i], pts[i + 1], pts[i + 2]], [0, 1, 0]) for i in range(24)])
    x = np.pad(x, 200); n = (len(x) - 400) // HOP + 1
    fr = np.lib.stride_tricks.as_strided(x, (n, 400), (x.strides[0] * HOP, x.strides[0])) * np.hanning(400)
    m = np.log(np.abs(np.fft.rfft(fr, 512)) ** 2 @ _bank.T + 1e-5)
    m = (m - m.mean()) / (m.std() + 1e-6)
    return np.hstack([m, 2 * np.gradient(m, axis=0)])


def align(word, sylls):
    """Boundaries in samples of `word`: len(sylls)+1 values. Also the mean match cost (lower = better)."""
    w, off = trim(word); parts = [trim(s)[0] for s in sylls]
    A = feats(w); F = [feats(p) for p in parts]; B = np.vstack(F); ends = np.cumsum([len(f) for f in F])
    D = np.sqrt(np.maximum((A ** 2).sum(1)[:, None] + (B ** 2).sum(1) - 2 * A @ B.T, 0))
    n, m = D.shape; C = np.full((n, m), np.inf); P = np.zeros((n, m), np.int32)
    C[0] = np.where(np.arange(m) < 12, D[0], np.inf)
    for i in range(1, n):  # each word frame advances 0..4 template frames (clips are slower than running speech)
        cand = np.stack([np.concatenate([np.full(k, np.inf), C[i - 1][:m - k]]) + (0.25 if k != 2 else 0) for k in range(5)])
        P[i] = cand.argmin(0); C[i] = cand.min(0) + D[i]
    j = m - 1 - int(np.argmin(C[-1][::-1][:30])); cost = C[-1][j] / n; path = np.zeros(n, int)
    for i in range(n - 1, -1, -1): path[i] = j; j -= P[i][j]
    cuts = [int(np.searchsorted(path, e)) for e in ends[:-1]]
    return [off] + [off + c * HOP for c in cuts] + [off + len(w)], float(cost)
