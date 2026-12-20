# bob

3D modeling and path tracing for RattleOS. Ported from [Bndrwe/bob](https://github.com/Bndrwe/bob), version 0.1.10. See [LICENSE](LICENSE).

Upstream bob depends on Linux `std`. This port uses the RattleOS runtime for file and console I/O, and drops the `std` thread API. The modeling language and the renderer still come from bob.

The program is installed as `/bin/bob`. The login shell and `sh` can both run it.

## Commands

```text
bob version
bob spec
bob spec cli
bob eval [--json] [--render FILE.png] [--show] [--preview] [--spp N] [--size WxH] SCRIPT.pipe
bob render --out FILE.png [options] SCRIPT.pipe
bob inspect FILE.stl|FILE.obj
```

`bob spec` prints the language reference. Topics are `materials`, `scene`, `anim`, `sculta`, `cli`, and `all`.

`bob eval --json` checks each part and reports whether it is watertight, plus volume and bounding box. `--render` writes a PNG. `--show` paints the picture on the RattleOS screen for up to 12 seconds, or until a key is pressed. `--preview` shrinks a render wider than 400 pixels to 400 pixels wide, and caps samples per pixel at 8 when `--spp` is unset.

If the script does not set `render(threads=...)`, the render uses 4 threads.

## Examples

Write a script, then check it:

```text
write /work/box.pipe part = box(1, 1, 1)
bob eval --json /work/box.pipe
```

Use `sh` for a multi-line script:

```text
sh
cat > /work/gold.pipe <<'EOF'
sphere(0.5, segs=64) | mat("gold")
light("area", at=(-2,-3,4), look=(0,0,0), power=600, size=1)
camera((2,-2.5,1.8), (0,0,0), fov=35)
EOF
exit
bob eval --size 800x600 --spp 8 --show --render /work/gold.png /work/gold.pipe
```

`agent` calls the same `bob` through `/bin/bobmcp`. The MCP tools are `spec`, `eval`, `render`, and `inspect`.
