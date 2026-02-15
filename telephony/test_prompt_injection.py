
import sys
import os

# Add current dir to path to find main and schemes
sys.path.append(os.getcwd())

import main
import schemes

def test_giva_prompt():
    print("--- Testing GIVA Prompt Injection ---")
    prompt = main._read_prompt_text("giva")
    
    print(f"Prompt Length: {len(prompt)} characters")
    
    if "MATERNITY SCHEMES DATABASE" in prompt:
        print("✅ SUCCESS: Maternity Schemes injected into prompt.")
        # Print a snippet of the injected section
        start_idx = prompt.find("MATERNITY SCHEMES DATABASE")
        print("\nSnippet of injected content:")
        print(prompt[start_idx:start_idx+500])
    else:
        print("❌ FAILURE: Maternity Schemes NOT found in prompt.")
        print("\nFull Prompt for debugging:")
        print(prompt)

if __name__ == "__main__":
    test_giva_prompt()
