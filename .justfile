set positional-arguments

_default:
    @just --list

[doc('detect and download the current upstream release')]
sync *args:
    @bash scripts/sync.sh "$@"

[doc('build WordNet data and/or distribution formats')]
gen *args:
    @bash scripts/gen.sh "$@"

[doc('run static checks and WordNet content checks')]
check:
    @mise exec -- hk check --all
    @uv run scripts/check_wordnet.py
