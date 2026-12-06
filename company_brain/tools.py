import ast
import math
import operator


TOOLS = {
    "calculate": {
        "description": "Calculate a bounded arithmetic expression; no code execution.",
        "arguments": {"expression": "string, up to 200 characters"},
    },
    "save_document": {
        "description": "Save a Markdown document as a task deliverable, not to external systems.",
        "arguments": {"title": "string, up to 120 characters", "content": "string, up to 20000 characters"},
    },
    "search_twenty_companies": {
        "description": "Read up to five matching companies from the connected Twenty workspace. Search name or domain only; never modify CRM data.",
        "arguments": {"query": "string, 2 to 160 characters"},
    },
}


def allowed_tools(task_policy, settings):
    permitted = {name: dict(TOOLS[name]) for name in task_policy["allowed_tools"]
                 if name in settings.allowed_tools and name in TOOLS}
    if task_policy.get("process") and "save_document" in permitted:
        permitted["save_document"]["process_contract"] = task_policy["process"]
        if task_policy.get("quality_standard"):
            permitted["save_document"]["quality_requirements"] = {
                "version": task_policy["quality_standard"]["version"],
                "required_labels": ["Customer:", "Building or bounded question:", "Internal reviewer:"],
                "rules": task_policy["quality_standard"]["rules"],
                "claims": task_policy["quality_standard"]["claims"],
                "document_type": "Unpriced, non-binding scope brief only; no external actions",
            }
    return permitted


def validate_action(action, permitted):
    if not isinstance(action, dict):
        raise ValueError("Model action must be an object")
    if set(action) == {"answer"} and isinstance(action["answer"], str) and 0 < len(action["answer"]) <= 20000:
        return
    if set(action) != {"tool", "arguments"} or not isinstance(action["tool"], str) or action["tool"] not in permitted:
        raise ValueError("Model selected an ungranted tool or invalid action")
    arguments = action["arguments"]
    schema = TOOLS[action["tool"]]["arguments"]
    if not isinstance(arguments, dict) or set(arguments) != set(schema):
        raise ValueError("Tool arguments do not match the server schema")
    limits = {"expression": 200, "title": 120, "content": 20000, "query": 160}
    if any(not isinstance(value, str) or not value.strip() or len(value) > limits[key] for key, value in arguments.items()):
        raise ValueError("Tool arguments exceed allowed types or sizes")


def calculate(expression):
    tree = ast.parse(expression, mode="eval")
    if len(list(ast.walk(tree))) > 60:
        raise ValueError("Expression is too complex")
    operations = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
                  ast.Div: operator.truediv, ast.Mod: operator.mod}

    def evaluate(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = node.value
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = evaluate(node.operand) * (-1 if isinstance(node.op, ast.USub) else 1)
        elif isinstance(node, ast.BinOp) and type(node.op) in operations:
            value = operations[type(node.op)](evaluate(node.left), evaluate(node.right))
        else:
            raise ValueError("Only numbers, parentheses, +, -, *, /, and % are allowed")
        if abs(value) > 1e15 or not math.isfinite(value):
            raise ValueError("Calculation exceeds numeric limits")
        return value

    return {"value": evaluate(tree.body)}
