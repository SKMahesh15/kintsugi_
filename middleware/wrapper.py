import re
import os
import sys
import asyncio
import json
import subprocess
from urllib.parse import urlparse

# Import your test script
from middleware.testware.script import run_arcane_jobs_flow

# Import the 2 Healing Layers
from middleware.layer1 import layer1_match
from middleware.layer2 import layer2_match

# Testware locations
TESTWARE_DIR = os.path.join("middleware", "testware")
TEST_JSON_DIR = os.path.join(TESTWARE_DIR, "test_json")
SCRIPT_PATH = os.path.join(TESTWARE_DIR, "script.py")


def load_json(filepath):
    with open(filepath, "r") as file:
        data = json.load(file)
    return data


def node_from_snapshot(snapshot):
    """Convert a structured test_json snapshot into the flat node format the layers use."""
    identity = snapshot.get('layer_1_identity', {}) or {}
    semantics = snapshot.get('layer_3_semantics', {}) or {}
    node_id = identity.get('id')

    return {
        'tag': identity.get('tag'),
        'id': node_id,
        'classes': identity.get('classes', []) or [],
        'innerText': semantics.get('inner_text', ''),
        'role': semantics.get('role', ''),
        'ariaLabel': semantics.get('aria_label', ''),
        'placeholder': semantics.get('placeholder', ''),
        'xpath': f"//*[@id='{node_id}']" if node_id else None,
    }


def normalize_dom(data):
    """Accept either a list of nodes or a single structured snapshot."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and 'layer_1_identity' in data:
        return [node_from_snapshot(data)]
    return [data]


def rewrite_and_rerun_script(script_filename, broken_line, broken_selector, healed_selector):
    """Physically modifies the script file with the new #id and reruns it."""
    # Replace the broken #id with the new #id in the exact line of code
    healed_line = broken_line.replace(broken_selector, healed_selector)

    print(f"Modifying {script_filename}")
    print(f"Removing: {broken_selector}")
    print(f"Injecting: {healed_selector}")

    # Read, replace, and overwrite the script file
    with open(script_filename, 'r') as file:
        script_content = file.read()

    script_content = script_content.replace(broken_line, healed_line)

    with open(script_filename, 'w') as file:
        file.write(script_content)

    print(f"\nRerunning {script_filename} with healed selector...")
    subprocess.run([sys.executable, script_filename])


def get_id_from_xpath(xpath, current_dom):
    """Helper to map a returned xpath back to its CSS ID."""
    if not xpath:
        return None
    for node in current_dom:
        if node.get('xpath') == xpath:
            node_id = node.get('id')
            if node_id:
                return f"#{node_id}"
    return None


async def main():
    print("Initial Run...")
    pageUrl, exCode, frames = await run_arcane_jobs_flow()

    if exCode == 1:
        print(f"\nScript Crashed! Intercepting failure on {pageUrl}")

        errorCodeLine = frames[0].line
        print(errorCodeLine)
        match = re.search(r'["\'](#[^"\']+)["\']', errorCodeLine)

        if not match:
            print("Could not parse broken selector from code. Exiting.")
            return

        broken_selector = match.group(1)
        idUs = broken_selector.replace("#", '')
        print(f"Broken ID identified: {idUs}")

        path = urlparse(pageUrl).path
        prevUrlName = os.path.basename(path).split(".")[0]

        prevJson = normalize_dom(load_json(os.path.join(TEST_JSON_DIR, f"{prevUrlName}_s.json")))
        currJson = normalize_dom(load_json(os.path.join(TEST_JSON_DIR, f"{prevUrlName}_us.json")))

        prevJsonDict = None
        for node in prevJson:
            if node.get('id') == idUs:
                prevJsonDict = node
                break

        if not prevJsonDict:
            print(f"Could not find ID '{idUs}' in the previous success DOM. Cannot heal.")
            return

        print("\nInitiating Kintsugi Fallback Sequence...")
        healed_selector = None

        # ==========================================
        # LAYER 1: BRUTE FORCE (Exact matches)
        # ==========================================
        print("Executing Layer 1 (Brute Force)...")
        l1_node = layer1_match(prevJsonDict, currJson)
        if l1_node and l1_node.get('id'):
            print("Layer 1 Success: Found exact match.")
            healed_selector = f"#{l1_node['id']}"

        # ==========================================
        # LAYER 2: SEMANTIC (Vector Embeddings)
        # ==========================================
        if not healed_selector:
            print("Layer 1 Failed. Escalating to Layer 2 (Semantic Embeddings)...")
            l2_xpath, l2_score = layer2_match(prevJsonDict, currJson)

            # Using the result regardless of score threshold
            if l2_xpath:
                print(f"Layer 2 Found Match (Score: {l2_score})")
                healed_selector = get_id_from_xpath(l2_xpath, currJson)

        # ==========================================
        # RESOLUTION
        # ==========================================
        if healed_selector:
            print(f"\nTarget Locked! Healed Selector: {healed_selector}")
            rewrite_and_rerun_script(SCRIPT_PATH, errorCodeLine, broken_selector, healed_selector)
        else:
            print("\nAll Layers Failed to find a valid #id. Escalate to Layer 3 (LLM).")


if __name__ == "__main__":
    asyncio.run(main())
