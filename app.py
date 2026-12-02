"""
AI Lead Agent - Flask dashboard ("Command Center")

Run:   python app.py      then open http://127.0.0.1:5000
"""
from flask import Flask, jsonify, render_template, request

import config
from core.agent_runner import AgentRunner

app = Flask(__name__)

if config.DEMO_MODE:
    from core.demo import demo_deps
    runner = AgentRunner(deps_factory=demo_deps)
else:
    runner = AgentRunner()


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/state")
def api_state():
    after = request.args.get("after", default=0, type=int)
    snap = runner.snapshot(after=after)
    snap["config_issues"] = config.config_issues()
    return jsonify(snap)


@app.post("/api/start")
def api_start():
    ok, message = runner.start()
    return jsonify(ok=ok, message=message), (200 if ok else 400)


@app.post("/api/stop")
def api_stop():
    ok, message = runner.stop()
    return jsonify(ok=ok, message=message), (200 if ok else 400)


if __name__ == "__main__":
    print(f"\n  AI Lead Agent dashboard -> http://{config.HOST}:{config.PORT}")
    if config.DEMO_MODE:
        print("  DEMO MODE: fake leads, no emails, no API calls")
    elif config.DRY_RUN:
        print("  DRY RUN: emails are generated but NOT sent")
    for issue in config.config_issues():
        print(f"  [setup] {issue}")
    print()
    # debug reloader is OFF on purpose: it would start the agent thread twice
    app.run(host=config.HOST, port=config.PORT, debug=False, threaded=True)
