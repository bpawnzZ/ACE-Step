#!/bin/bash
# Direct patch for diffusers torch_utils.py using sed

set -e

echo "Patching diffusers to handle missing torch.xpu..."

# Find the torch_utils.py file
TORCH_UTILS_PATH=$(find /opt/venv -name "torch_utils.py" -path "*/diffusers/utils/*" 2>/dev/null | head -1)

if [ -z "$TORCH_UTILS_PATH" ]; then
    TORCH_UTILS_PATH=$(find /usr/local/lib -name "torch_utils.py" -path "*/diffusers/utils/*" 2>/dev/null | head -1)
fi

if [ -z "$TORCH_UTILS_PATH" ]; then
    echo "ERROR: Could not find torch_utils.py"
    exit 1
fi

echo "Found torch_utils.py at: $TORCH_UTILS_PATH"

# Backup the file
cp "$TORCH_UTILS_PATH" "${TORCH_UTILS_PATH}.backup"

# Patch the file - replace torch.xpu.empty_cache with a safe version
# First, try to find and replace the exact line
if grep -q '"xpu": torch.xpu.empty_cache' "$TORCH_UTILS_PATH"; then
    echo "Patching pattern: \"xpu\": torch.xpu.empty_cache"
    sed -i 's/"xpu": torch.xpu.empty_cache/"xpu": (torch.xpu.empty_cache if hasattr(torch, "xpu") else lambda: None)/g' "$TORCH_UTILS_PATH"
elif grep -q "'xpu': torch.xpu.empty_cache" "$TORCH_UTILS_PATH"; then
    echo "Patching pattern: 'xpu': torch.xpu.empty_cache"
    sed -i "s/'xpu': torch.xpu.empty_cache/'xpu': (torch.xpu.empty_cache if hasattr(torch, 'xpu') else lambda: None)/g" "$TORCH_UTILS_PATH"
else
    echo "WARNING: Could not find exact xpu pattern"
    echo "Trying to patch any occurrence of torch.xpu.empty_cache..."

    # Use Python for more complex patching
    python3 -c "
import re
with open('$TORCH_UTILS_PATH', 'r') as f:
    content = f.read()

# Replace torch.xpu.empty_cache with a safe version
# Pattern: could be in dictionary or assignment
patched = re.sub(r'torch\.xpu\.empty_cache',
                 r'(torch.xpu.empty_cache if hasattr(torch, \"xpu\") else lambda: None)',
                 content)

with open('$TORCH_UTILS_PATH', 'w') as f:
    f.write(patched)
"
fi

echo "Patch applied successfully!"

# Also add a monkey patch at the module level to ensure torch.xpu exists
echo "Adding monkey patch for torch.xpu..."
python3 -c "
import sys
import os

# Find the torch_utils.py directory to add __init__.py patch
torch_utils_dir = os.path.dirname('$TORCH_UTILS_PATH')
init_py = os.path.join(torch_utils_dir, '__init__.py')

# Read existing __init__.py or create empty
if os.path.exists(init_py):
    with open(init_py, 'r') as f:
        content = f.read()
else:
    content = ''

# Add monkey patch at the beginning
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
        @staticmethod
        def device_count():
            return 0
        @staticmethod
        def get_device_properties(device):
            class DummyProps:
                total_memory = 0
                name = 'Dummy XPU'
            return DummyProps()
    torch.xpu = DummyXPU()
'''

# Add patch if not already there
if 'DummyXPU' not in content:
    with open(init_py, 'w') as f:
        f.write(monkey_patch + '\\n\\n' + content)
    print('Added monkey patch to __init__.py')
else:
    print('Monkey patch already exists in __init__.py')
"

echo "All patches applied successfully!"