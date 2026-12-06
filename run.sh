#!/bin/bash

case "$1" in
	r)
		shift
		.venv/bin/python3 databuilder/cli/main.py "$@"
		;;
	t)
		shift
		pytest "$@"
		;;
	*)
		shift
		echo "invalid option: $@"
esac
