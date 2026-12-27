import argparse
import sys
from decimal import Decimal

from pydantic import ValidationError

from app.llm.base import ChatError
from app.llm.chat import Chat
from app.llm.groq_provider import live_provider
from app.llm.settings import ChatSettings


def turn(chat: Chat, text: str, rates: tuple[Decimal, Decimal] | None) -> None:
    print("Student> ", end="", flush=True)
    try:
        chat.ask(text, lambda fragment: print(fragment, end="", flush=True))
    except ChatError as exc:
        print(f"\nTurn not saved. {exc}", end="")
    print(f"\nTurn    {chat.turn.display(rates)}")
    print(f"Session {chat.total.display(rates)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="DryRun student chat")
    parser.add_argument("--demo", action="store_true", help="Run an offline scripted example")
    if parser.parse_args().demo:
        from app.cli.demo import demo

        demo(turn)
        return 0

    try:
        settings = ChatSettings()
    except ValidationError as error:
        fields = ", ".join(str(item["loc"][0]).upper() for item in error.errors())
        print(f"Invalid settings: {fields}", file=sys.stderr)
        return 2
    if not settings.groq_api_key.get_secret_value().strip() or not settings.groq_model.strip():
        print("Set GROQ_API_KEY and GROQ_MODEL in .env or use --demo.", file=sys.stderr)
        return 2

    print(f"Groq / {settings.groq_model} | Messages go to Groq. Use sample data only.")
    print("Check your free plan first. /reset clears memory, /quit exits.")
    with live_provider(settings) as provider:
        chat = Chat(
            provider, settings.chat_window, settings.chat_temperature, settings.chat_max_tokens
        )
        while True:
            text = input("Teacher> ").strip()
            if text == "/quit":
                break
            if text == "/reset":
                chat.history.clear()
                chat.summary = ""
                print("Memory cleared. Session usage retained.")
            elif text:
                turn(chat, text, settings.rates)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (EOFError, KeyboardInterrupt):
        print("\nChat closed.")
