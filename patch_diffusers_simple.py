#!/usr/bin/env python3
"""
Simple patch for diffusers torch_utils.py to handle missing torch.xpu
This directly modifies the installed file to fix the AttributeError.
"""

import os
import sys

def patch_torch_utils():
    """Find and patch diffusers/utils/torch_utils.py"""
    # Try to find the file in common locations
    possible_paths = [
        "/opt/venv/lib/python3.10/site-packages/diffusers/utils/torch_utils.py",
        "/usr/local/lib/python3.10/dist-packages/diffusers/utils/torch_utils.py",
        "/app/venv/lib/python3.10/site-packages/diffusers/utils/torch_utils.py",
    ]

    torch_utils_path = None
    for path in possible_paths:
        if os.path.exists(path):
            torch_utils_path = path
            break

    if not torch_utils_path:
        # Try to find it using Python
        try:
            import diffusers
            import inspect
            torch_utils_path = inspect.getfile(diffusers.utils.torch_utils)
        except:
            # Last resort: search in site-packages
            import site
            for path in site.getsitepackages():
                test_path = os.path.join(path, 'diffusers', 'utils', 'torch_utils.py')
                if os.path.exists(test_path):
                    torch_utils_path = test_path
                    break

    if not torch_utils_path:
        print("ERROR: Could not find diffusers/utils/torch_utils.py")
        sys.exit(1)

    print(f"Found torch_utils.py at: {torch_utils_path}")

    # Read the file
    with open(torch_utils_path, 'r') as f:
        content = f.read()

    # Look for the problematic line
    lines = content.split('\n')
    patched = False

    for i, line in enumerate(lines):
        # Look for lines containing "xpu": torch.xpu.empty_cache
        if ('"xpu": torch.xpu.empty_cache' in line or
            "'xpu': torch.xpu.empty_cache" in line):

            print(f"Found xpu line at {i+1}: {line}")

            # Replace with a version that handles missing torch.xpu
            # We need to create a dummy function if torch.xpu doesn't exist
            old_line = line

            # Check if it's in a dictionary (ends with comma)
            if line.strip().endswith(','):
                # It's in a dictionary, replace the entire line
                # Create a lambda that safely calls torch.xpu.empty_cache if it exists
                new_line = line.replace(
                    'torch.xpu.empty_cache',
                    '(lambda: torch.xpu.empty_cache() if hasattr(torch, "xpu") else None)'
                )
            else:
                # Not in dictionary, might be a direct assignment
                # Use a safer version
                new_line = line.replace(
                    'torch.xpu.empty_cache',
                    'getattr(torch.xpu, "empty_cache", lambda: None)'
                )

            lines[i] = new_line
            patched = True
            print(f"Patched to: {new_line}")
            break

    if not patched:
        # Try a different pattern - maybe it's a dictionary value
        for i, line in enumerate(lines):
            if 'torch.xpu.empty_cache' in line:
                print(f"Found torch.xpu.empty_cache at line {i+1}: {line}")
                # Replace with a safer version
                # We'll add a helper function at the top and use it here

                # First, check if we need to add import
                if 'import torch' not in '\n'.join(lines[:20]):
                    # Add import at the beginning
                    lines.insert(0, 'import torch')
                    i += 1  # Adjust index because we inserted a line

                # Replace the line with a conditional
                new_line = line.replace(
                    'torch.xpu.empty_cache',
                    '(torch.xpu.empty_cache if hasattr(torch, "xpu") else lambda: None)'
                )
                lines[i] = new_line
                patched = True
                print(f"Patched to: {new_line}")
                break

    if patched:
        # Write the patched file
        with open(torch_utils_path, 'w') as f:
            f.write('\n'.join(lines))
        print(f"Successfully patched {torch_utils_path}")
        return True
    else:
        print("WARNING: Could not find the torch.xpu.empty_cache line to patch")
        print("The file might already be patched or have a different structure.")

        # Try a different approach: add a monkey patch at the end of the file
        monkey_patch = '''
# Monkey patch for PyTorch < 2.2 without xpu support
import torch
if not hasattr(torch, 'xpu'):
    class DummyXPU:
        @staticmethod
        def empty_cache():
            pass
        @staticmethod
        def is_available():
            return False
    torch.xpu = DummyXPU()
'''

        # Add the monkey patch at the end
        lines.append(monkey_patch)
        with open(torch_utils_path, 'w') as f:
            f.write('\n'.join(lines))
        print("Added monkey patch to handle missing torch.xpu")
        return True

if __name__ == '__main__':
    patch_torch_utils()