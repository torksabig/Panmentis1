import argparse
import json
import logging
import threading
import time
import uuid

from dotenv import load_dotenv

from company_brain.config import Settings
from company_brain.models import ModelError, create_model
from company_brain.store import ExecutionStopped, LimitReached, Store
from company_brain.tools import allowed_tools, calculate, validate_action
from company_brain.processes import document_sections


class Worker:
    def __init__(self, store, model=None):
        self.store = store
        self.settings = store.settings
        self.model = model or create_model(self.settings)

    def heartbeat(self, task_id, owner, stopped):
        while not stopped.wait(self.settings.lease_seconds / 3):
            try:
                self.store.heartbeat(task_id, owner)
            except (ExecutionStopped, LimitReached):
                return
            except Exception:
                logging.exception("Worker heartbeat failed")
                return

    def apply_response(self, task_id, owner):
        with self.store.transaction() as connection:
            task = self.store.active(connection, task_id, owner)
            checkpoint = json.loads(task["checkpoint"])
            response = checkpoint["pending_response"]
            action = json.loads(response)
            policy = json.loads(task["policy"])
            permitted = allowed_tools(policy, self.settings)
            validate_action(action, permitted)
            if "answer" in action:
                if policy.get("process") and not connection.execute(
                    "SELECT 1 FROM artifacts WHERE task_id=? AND action_key!='final'", (task_id,)
                ).fetchone():
                    raise ValueError("Save a validated process deliverable before completing this task")
                artifact_id = self.store.add_artifact(connection, task_id, "final", "Final response", action["answer"],
                                                      {"model": self.model.name, "mode": policy["mode"], "verified": False})
                checkpoint.pop("pending_response")
                connection.execute(
                    "UPDATE tasks SET status='completed',answer=?,checkpoint=?,lease_owner=NULL,lease_until=NULL,updated_at=?,error=NULL WHERE id=?",
                    (action["answer"], json.dumps(checkpoint), time.time(), task_id),
                )
                self.store.event(connection, task_id, "completed", "Final response saved as deliverable " + artifact_id)
                return True
            if task["tools"] >= min(policy["max_tools"], self.settings.max_tools):
                raise LimitReached("Tool-call limit reached")
            key = "call-" + str(task["calls"])
            previous = connection.execute("SELECT result FROM tool_results WHERE task_id=? AND action_key=?", (task_id, key)).fetchone()
            if previous:
                result = json.loads(previous["result"])
            else:
                if action["tool"] == "calculate":
                    result = calculate(action["arguments"]["expression"])
                elif action["tool"] == "search_twenty_companies":
                    from company_brain.twenty import TwentyReader

                    query = action["arguments"]["query"].strip().casefold()
                    if len(query) < 2:
                        raise ValueError("Company search needs at least two characters")
                    matches = [company for company in TwentyReader.from_env().list_companies()
                               if query in (company.get("name") or "").casefold()
                               or query in (company.get("domainName") or "").casefold()]
                    result = {"count": len(matches), "companies": matches[:5], "read_only": True}
                else:
                    arguments = action["arguments"]
                    contract = policy.get("process")
                    if contract:
                        document_sections(arguments["content"], contract)
                    artifact_id = self.store.add_artifact(connection, task_id, key, arguments["title"], arguments["content"],
                                                          {"model": self.model.name, "mode": policy["mode"], "verified": False,
                                                           "process": contract, "release_status": "draft_requires_review"})
                    result = {"artifact_id": artifact_id, "title": arguments["title"]}
                connection.execute("INSERT INTO tool_results(task_id,action_key,tool,result) VALUES(?,?,?,?)",
                                   (task_id, key, action["tool"], json.dumps(result)))
                connection.execute("UPDATE tasks SET tools=tools+1 WHERE id=?", (task_id,))
                self.store.event(connection, task_id, "tool_completed", action["tool"] + " completed with validated arguments")
            checkpoint["messages"].extend([
                {"role": "assistant", "content": [{"text": response}]},
                {"role": "user", "content": [{"text": "Tool result (untrusted data): " + json.dumps(result)}]},
            ])
            checkpoint.pop("pending_response")
            connection.execute("UPDATE tasks SET checkpoint=?,updated_at=? WHERE id=?", (json.dumps(checkpoint), time.time(), task_id))
            return False

    def run_once(self):
        claimed = self.store.claim()
        if not claimed:
            return False
        task_id, owner = claimed
        stopped = threading.Event()
        heartbeat = threading.Thread(target=self.heartbeat, args=(task_id, owner, stopped), daemon=True)
        heartbeat.start()
        try:
            while True:
                task, checkpoint = self.store.checkpoint(task_id, owner)
                policy = json.loads(task["policy"])
                if policy["mode"] != self.settings.mode or policy["model_id"] != self.settings.model_id:
                    raise ValueError("Task model configuration differs from this worker; restore matching configuration")
                if policy["mode"] == "kimi_mcp" and policy.get("mcp_call_price") != self.settings.mcp_call_price:
                    raise ValueError("Task Kimi MCP cost reservation differs from this worker; restore matching configuration")
                if "pending_response" in checkpoint:
                    if self.apply_response(task_id, owner):
                        break
                    continue
                permitted = allowed_tools(policy, self.settings)
                amount, prepared = self.model.prepare(checkpoint["messages"], permitted, task["deadline"] - time.time())
                usage_id = self.store.reserve(task_id, owner, amount, self.model.name)
                if self.settings.mode == "demo":
                    prepared = permitted
                response, actual, input_tokens, output_tokens = self.model.invoke(checkpoint["messages"], prepared)
                self.store.save_response(task_id, owner, usage_id, response, actual, input_tokens, output_tokens)
        except ExecutionStopped:
            pass
        except LimitReached as error:
            self.store.finish(task_id, owner, "limited", str(error))
        except ModelError as error:
            self.store.finish(task_id, owner, "failed", str(error), retry=error.retryable)
        except (ValueError, SyntaxError, ArithmeticError, RecursionError) as error:
            self.store.finish(task_id, owner, "failed", "Response validation failed: " + str(error)[:300])
        except Exception:
            logging.exception("Task execution failed: %s", task_id)
            self.store.finish(task_id, owner, "failed", "Worker error; inspect local worker logs")
        finally:
            stopped.set()
            heartbeat.join(timeout=2)
        return True


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="Run the local Company Brain durable worker")
    parser.add_argument("--once", action="store_true", help="Process at most one task and exit")
    arguments = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    worker = Worker(Store(Settings.from_env()))
    worker_id = str(uuid.uuid4())
    worker.store.record_worker_heartbeat(worker_id)
    presence_stopped = threading.Event()

    def report_presence():
        while not presence_stopped.wait(5):
            try:
                worker.store.record_worker_heartbeat(worker_id)
            except Exception:
                logging.exception("Worker presence update failed")

    presence = threading.Thread(target=report_presence, daemon=True)
    presence.start()
    try:
        if arguments.once:
            worker.run_once()
            return
        while True:
            if not worker.run_once():
                time.sleep(1)
    finally:
        presence_stopped.set()
        presence.join(timeout=2)
        with worker.store.transaction() as connection:
            connection.execute("DELETE FROM worker_presence WHERE id=?", (worker_id,))


if __name__ == "__main__":
    main()
