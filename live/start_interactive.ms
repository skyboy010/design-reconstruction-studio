-- Invoked only by interactive_launch.py, never installed in Max startup.
(
    if maxFileName != "" or objects.count != 0 do throw "Expected a new blank scene"
    local entry = (getFilenamePath (getSourceFileName())) + "interactive_max.py"
    python.ExecuteFile entry
)
