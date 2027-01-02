import sys

def convert_to_bf(text: str) -> str:
    result = []
    prev_val = 0
    for char in text:
        code = ord(char)
        if code > 127:
            raise ValueError(f"ASCII範囲外の文字です: {char}")
        step = code - prev_val
        if step > 0:
            result.append("スターリン スターリン スターリン スターリン マレンコフ" * step)
        elif step < 0:
            result.append("スターリン スターリン スターリン スターリン スターリン マレンコフ" * (-step))
        result.append("スターリン スターリン スターリン スターリン スターリン スターリン マレンコフ\n")
        prev_val = code
    return "".join(result)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print('使用例: python text_to_bf.py "Hello, world!"', file=sys.stderr)
        sys.exit(1)

    target_text = " ".join(sys.argv[1:])
    #print(convert_to_bf(target_text))
    with open("example/output.txt", "w", encoding="utf-8") as f:
        f.write(convert_to_bf(target_text))