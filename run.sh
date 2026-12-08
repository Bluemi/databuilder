#!/bin/bash

case "$1" in
	test)
		shift
		pytest "$@"
		;;
	*)
		shift
		.venv/bin/python3 databuilder/cli/main.py "$@"
		;;
esac
