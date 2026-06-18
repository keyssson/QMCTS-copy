import pickle
import sys
import os

def extract(pkl_path):
    with open(pkl_path, 'rb') as f:
        data_list = pickle.load(f)
    
    os.makedirs("extracted_proofs1", exist_ok=True)
    
    for i, item in enumerate(data_list):
        # 拼接完整代码
        content = f"import Mathlib\nimport Aesop\n\nopen BigOperators Real Nat Topology Rat\n\n{item['formal_statement']}{item['proof_code']}"
        filename = f"extracted_proofs1/{item['problem_name']}_proof_{i}.lean"
        with open(filename, 'w') as f_out:
            f_out.write(content)
        print(f"成功导出到: {filename}")

if __name__ == "__main__":
    extract(sys.argv[1])
