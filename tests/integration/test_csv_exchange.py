import sys
from exchange import verify

if __name__ == "__main__":
    verify("csv", sys.argv[1], sys.argv[2])
