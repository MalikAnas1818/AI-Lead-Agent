import time
import config
from core.agent_runner import AgentRunner


def main():
    print("====================================")
    print("      AI LEAD AGENT STARTING")
    print("====================================")
    print(f"Daily limit: {config.DAILY_LIMIT}")
    print(f"Dry run: {config.DRY_RUN}")
    print(f"Demo mode: {config.DEMO_MODE}")
    print()

    if config.DEMO_MODE:
        from core.demo import demo_deps
        runner = AgentRunner(deps_factory=demo_deps)
    else:
        runner = AgentRunner()

    ok, message = runner.start()

    if not ok:
        raise RuntimeError(message)

    print(message)

    # Agent background thread mein run hota hai.
    # GitHub Actions ko tab tak alive rakhna hai jab tak agent finish na ho.
    while runner.is_running():
        time.sleep(5)

    state = runner.snapshot()
    print()
    print("====================================")
    print("       AI LEAD AGENT FINISHED")
    print("====================================")
    print(f"Status: {state['status']}")
    print(f"Message: {state['message']}")
    print(f"Sent: {state['daily']['sent']}")
    print(f"Failed: {state['daily']['failed']}")

    if state["status"] == "error":
        raise RuntimeError(state["message"])


if __name__ == "__main__":
    main()