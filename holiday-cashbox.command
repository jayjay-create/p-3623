#!/bin/sh
# Double-click this file to start the program. Closing the window ends it.
cd "$(dirname "$0")/src" || exit 1

# The window of a double-click may not search where uv is installed.
uv=$(command -v uv) || for uv in "$HOME/.local/bin/uv" /opt/homebrew/bin/uv /usr/local/bin/uv; do
    [ -x "$uv" ] && break
done

python=$("$uv" python find --offline --no-python-downloads --no-project --system 3.14) || exit 1
exec "$python" -E -s -B -m holiday_cashbox "$@"
