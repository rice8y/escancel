import subprocess
import os
import json
import tempfile
from datetime import datetime, timedelta
from prompt_toolkit.application import Application
from prompt_toolkit.layout import Layout, HSplit
from prompt_toolkit.widgets import CheckboxList, Frame, Label
from prompt_toolkit.key_binding import KeyBindings

UID = os.getuid()
CACHE_FILE = os.path.join(tempfile.gettempdir(), f"scancel_cache_{UID}.json")
CACHE_TTL = timedelta(seconds=10)

def fetch_jobs():
    try:
        if os.path.exists(CACHE_FILE):
            mtime = datetime.fromtimestamp(os.path.getmtime(CACHE_FILE))
            if datetime.now() - mtime < CACHE_TTL:
                with open(CACHE_FILE, "r") as f:
                    return json.load(f)
    except:
        pass

    user = os.getenv("USER") or str(UID)
    try:
        result = subprocess.run(
            ["squeue", "-u", user, "-h", "-o", "%A|%j|%M|%N"],
            text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
        )
        jobs = []
        for line in result.stdout.strip().split("\n"):
            if line:
                job_id, name, time, node = line.split("|")
                jobs.append({"id": job_id, "name": name, "time": time, "node": node})
        with open(CACHE_FILE, "w") as f:
            json.dump(jobs, f)
        return jobs
    except:
        return []

def main():
    jobs = fetch_jobs()
    if not jobs:
        print("No jobs found.")
        return

    items = [(job["id"], f"{job['id']:>8} | {job['name']:<20} | {job['time']:<8} | {job['node']}") for job in jobs]
    checkbox_list = CheckboxList(values=items)

    kb = KeyBindings()

    @kb.add("c-c")
    @kb.add("q")
    def exit_app(event):
        """Exit without cancelling"""
        event.app.exit(result=[])

    @kb.add("enter", eager=True)
    def confirm_selection(event):
        selected_ids = list(checkbox_list.current_values)
        event.app.exit(result=selected_ids)

    root_container = HSplit([
        Label("Arrow keys: move, Space: toggle, Enter: confirm, q/Ctrl-C: cancel"),
        Frame(checkbox_list, title="Your Jobs")
    ])

    app = Application(layout=Layout(root_container), key_bindings=kb, full_screen=True)
    selected_jobs = app.run()

    if not selected_jobs:
        print("No jobs selected. Exiting.")
        return

    print("\nSelected jobs to cancel:")
    for job_id in selected_jobs:
        print(f"- {job_id}")

    confirm = input("Proceed with cancellation? [y/N]: ").strip().lower()
    if confirm == "y":
        subprocess.run(["scancel"] + selected_jobs)
        print("Cancelled:", ", ".join(selected_jobs))
    else:
        print("Cancellation aborted.")

if __name__ == "__main__":
    main()