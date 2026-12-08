"""Ask one handbook question from the command line."""
import sys

from rag import format_reply, load_chain

if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "What is a biosafety cabinet?"
    print(format_reply(*load_chain()(question)))
