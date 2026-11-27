from mcp.server.mcpserver import MCPServer
from pathlib import Path
from mcp.server.mcpserver.exceptions import ToolError

mcp = MCPServer("harness-demo")
WORKSPACE_DIR = Path(__file__).resolve().parent.parent /"workspace"
# memory_file = "MEMORY.md"

def safe_path(file_name: str) -> Path:
    """Return the full path, but only if it stays inside the workspace."""
    path = (WORKSPACE_DIR / file_name).resolve()
    if not path.is_relative_to(WORKSPACE_DIR):
        raise ToolError(f"'{file_name}' is outside the workspace")
    return path

@mcp.tool()
def list_files() -> str:
    """List files in the current directory."""
    workspace = Path(WORKSPACE_DIR)
    return "\n".join(file.name for file in workspace.iterdir()) or "(empty directory)"

@mcp.tool()
def read_file(file_name: str) -> str:
    """Read the contents of a file."""
    file_path = safe_path(file_name)
    if not file_path.exists():
        return f"Error: File '{file_name}' does not exist."
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()

@mcp.tool()
def write_file(file_name: str, content: str) -> str:
    """Write content to a file."""
    file_path = safe_path(file_name)
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(content)
    return f"File '{file_name}' written successfully."

@mcp.tool()
def delete_file(file_name: str) -> str:
    """Delete a file."""
    file_path = safe_path(file_name)
    if not file_path.exists():
        return f"Error: File '{file_name}' does not exist."
    file_path.unlink()
    return f"File '{file_name}' deleted successfully."

@mcp.tool()
def append_file(file_name: str, content: str) -> str:
    """Add text to the end of a file. Creates the file if it does not exist."""
    file_path = safe_path(file_name)
    with open(file_path, "a", encoding="utf-8") as f:
        f.write(content + "\n")
    return f"Added to '{file_name}'."

# def save_memory(fact: str) -> str:
#     """Append a fact to the long term memory."""
#     with open(memory_file, "a", encoding="utf-8") as f:
#       f.write(fact + "\n")
#     return f"Fact saved to memory: {fact}"

if __name__ == "__main__":
    mcp.run()
