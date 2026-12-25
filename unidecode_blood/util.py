"""The `unidecode` command."""
import argparse
import io
import locale
import os
import sys

from unidecode_blood import unidecode


def fatal(msg):
    sys.stderr.write(msg + "\n")
    sys.exit(1)


def main():
    default_encoding = locale.getpreferredencoding()
    parser = argparse.ArgumentParser(
        description="Transliterate Unicode text into ASCII. FILE is path to file to transliterate. "
                    "Standard input is used if FILE is omitted and -c is not specified.")
    parser.add_argument('-e', '--encoding', metavar='ENCODING', default=default_encoding,
                        help='Specify an encoding (default is %s)' % (default_encoding,))
    parser.add_argument('-c', metavar='TEXT', dest='text', help='Transliterate TEXT instead of FILE')
    parser.add_argument('path', nargs='?', metavar='FILE')
    args = parser.parse_args()

    if args.path and args.text:
        fatal("Can't use both FILE and -c option")
    if args.path:
        stream = open(args.path, 'rb')
    elif args.text:
        stream = io.BytesIO(os.fsencode(args.text) + b'\n')
    else:
        stream = sys.stdin.buffer

    with stream:
        for number, line in enumerate(stream):
            try:
                text = line.decode(args.encoding)
            except UnicodeDecodeError as e:
                fatal('Unable to decode input line %s: %s, start: %d, end: %d'
                      % (number, e.reason, e.start, e.end))
            sys.stdout.write(unidecode(text))
