import json
import sys
import urllib.request

TEXTS = [
    "What's the weather like tomorrow in Vilnius?",
    "Can you recommend a good pizza recipe?",
    "How do I reset my Netflix password?",
    "Who won the football match last night?",
    "Write me a poem about autumn leaves.",
    "My flight to Barcelona got cancelled, what should I do?",
    "How many calories are in a banana?",
    "Translate hello to Spanish please",
    "Is the museum open on Sundays?",
    "The printer on the second floor is jammed again.",
    "What time does the gym close today?",
    "I need to book a dentist appointment next week.",
    "Tell me a joke about cats.",
    "How long should I boil an egg?",
    "My laptop screen is flickering, any ideas?",
    "What's the capital of Australia?",
    "Can you help me with my math homework?",
    "Recommend a sci-fi movie for tonight.",
    "Where is the nearest bus stop?",
    "How do I change the oil in my car?",
    "asdf qwerty zxcv",
    "hello",
    "???",
    "Lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod tempor",
    "ok thanks bye",
]


def main() -> None:
    url = sys.argv[1].rstrip("/") + "/predict"
    repeats = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    n = 0
    for _ in range(repeats):
        for text in TEXTS:
            req = urllib.request.Request(
                url, data=json.dumps({"text": text}).encode(),
                headers={"Content-Type": "application/json"},
            )
            urllib.request.urlopen(req, timeout=10).read()
            n += 1
    print(f"sent {n} off-topic requests")


if __name__ == "__main__":
    main()