import asyncio
import sys

import service


async def main(topic: str):
    result = await service.run(topic, on_update=lambda node, s: print(f"- {service.LABELS[node]}"))
    print("\n" + service.to_markdown(result))
    print(f"Saved to {service.RUNS}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles choke on some characters
    asyncio.run(main(" ".join(sys.argv[1:]) or "How do vector databases work?"))
