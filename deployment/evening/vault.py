import ctypes as c
import hashlib
import re
import smtplib
import ssl
import subprocess
import sys
from pathlib import Path

E = Path(__file__).resolve().parent
ACCOUNT = ("trendradar-" + hashlib.sha256(str(E).encode()).hexdigest()[:20]).encode()


def kc(name, new=None, delete=False):
    SEC = c.CDLL("/System/Library/Frameworks/Security.framework/Security")
    service = ("local.trendradar.evening." + name).encode()
    args = (None, len(service), service, len(ACCOUNT), ACCOUNT)
    n = c.c_uint32()
    buf = c.c_void_p()
    ptr = c.c_void_p()
    status = SEC.SecKeychainFindGenericPassword(
        *args, c.byref(n), c.byref(buf), c.byref(ptr)
    )
    if status not in [0, -25300]:
        raise RuntimeError("钥匙串读取失败 " + str(status))
    if status == 0:
        val = c.string_at(buf, n.value).decode()
        SEC.SecKeychainItemFreeContent(None, buf)
        if delete:
            status = SEC.SecKeychainItemDelete(ptr)
        elif new:
            status = SEC.SecKeychainItemModifyAttributesAndData(
                ptr, None, len(new), new
            )
        else:
            return val
    elif new:
        status = SEC.SecKeychainAddGenericPassword(*args, len(new), new, None)
    elif delete:
        return
    else:
        raise RuntimeError("未配置 " + name)
    if status:
        raise RuntimeError("钥匙串保存失败 " + str(status))


def ask(label):
    a = subprocess.run(
        [
            "/usr/bin/osascript",
            "-e",
            'tell application "System Events" to activate',
            "-e",
            'tell application "System Events" to display dialog "'
            + label
            + '。仅保存在本机登录钥匙串。" default answer "" with hidden answer buttons {"取消","保存"} default button "保存" cancel button "取消" with title "TrendRadar · 每日简报"',
            "-e",
            "text returned of result",
        ],
        capture_output=True,
    )
    if a.returncode or not a.stdout.strip():
        raise SystemExit("已取消")
    return a.stdout.strip()


if __name__ == "__main__":
    if "delete" in sys.argv:
        for name in ("deepseek", "smtp"):
            kc(name, delete=True)
        sys.exit()
    if "smtp" not in sys.argv:
        kc("deepseek", ask("1 / 2　请输入 DeepSeek API Key"))
        print("DeepSeek saved", flush=True)
    if "deepseek" not in sys.argv:
        sender = input("发件地址（QQ 邮箱）：").strip().lower()
        if not re.fullmatch(r"[a-z0-9_.+-]+@qq\.com", sender):
            raise SystemExit("需要 QQ 邮箱地址")
        code = ask("请输入 QQ 邮箱 SMTP 客户端授权码（非登录密码）")
        try:
            with smtplib.SMTP_SSL(
                "smtp.qq.com", 465, timeout=22, context=ssl.create_default_context()
            ) as s:
                s.login(sender, code.decode())
        except Exception as e:
            raise SystemExit(
                "SMTP 验证失败 "
                + type(e).__name__
                + " "
                + str(getattr(e, "smtp_code", ""))
            )
        kc("smtp", code)
        (E / "sender.txt").write_text(sender)
        print("SMTP verified and saved")
