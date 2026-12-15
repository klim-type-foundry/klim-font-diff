# hinting-diff

hinting-diff is now [klim-font-diff](https://pypi.org/project/klim-font-diff/).
This last release only installs klim-font-diff, so projects that haven't moved to
it yet keep working. See klim-font-diff's
[Renamed from hinting-diff](https://github.com/klim-type-foundry/klim-font-diff#renamed-from-hinting-diff)
for how to move.

## Publishing

This release is published once, by hand, after klim-font-diff 0.6.0 is on PyPI:

```shell
cd compat/hinting-diff
uv build --no-sources
uv publish
```
