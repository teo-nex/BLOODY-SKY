from pathlib import Path
src = Path("oracle.cjs").read_text()
for token in ["discount", "shipping", "checkout", "module.exports", "readFileSync", "JSON.stringify", "require.main"]:
    assert token in src, token
for token in ["child_process", "writeFile", "fetch(", "Math.random", "process.env"]:
    assert token not in src, token
