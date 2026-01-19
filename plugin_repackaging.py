#!/usr/bin/env python3
# author: Junjie.M
import os
import sys
import subprocess
import argparse
from pathlib import Path
import zipfile


class PluginRepackager:
    def __init__(self):
        self.DEFAULT_GITHUB_API_URL = "https://github.com"
        self.DEFAULT_MARKETPLACE_API_URL = "https://marketplace.dify.ai"
        self.DEFAULT_PIP_MIRROR_URL = "https://mirrors.aliyun.com/pypi/simple"

        # 获取环境变量或使用默认值
        self.GITHUB_API_URL = os.environ.get("GITHUB_API_URL", self.DEFAULT_GITHUB_API_URL)
        self.MARKETPLACE_API_URL = os.environ.get("MARKETPLACE_API_URL", self.DEFAULT_MARKETPLACE_API_URL)
        self.PIP_MIRROR_URL = os.environ.get("PIP_MIRROR_URL", self.DEFAULT_PIP_MIRROR_URL)

        # 获取当前目录和系统信息
        self.CURR_DIR = Path(__file__).resolve().parent
        os.chdir(self.CURR_DIR)
        self.USER = subprocess.check_output(['whoami'], text=True).strip()
        
        self.ARCH_NAME = subprocess.check_output(['uname', '-m'], text=True).strip()
        self.OS_TYPE = subprocess.check_output(['uname'], text=True).strip().lower()

        # 设置命令名称
        self.CMD_NAME = f"dify-plugin-{self.OS_TYPE}-amd64"
        if self.ARCH_NAME in ["arm64", "aarch64"]:
            self.CMD_NAME = f"dify-plugin-{self.OS_TYPE}-arm64"

        self.PIP_PLATFORM = ""
        self.PACKAGE_SUFFIX = "offline"

    def ensure_unzip_installed(self):
        """确保系统安装了unzip"""
        try:
            subprocess.run(['which', 'unzip'], check=True, stdout=subprocess.DEVNULL)
        except subprocess.CalledProcessError:
            print("Installing unzip ...")
            try:
                subprocess.run(['sudo', 'yum', '-y', 'install', 'unzip'], check=True)
            except subprocess.CalledProcessError:
                print("Install unzip failed.")
                sys.exit(1)

    def download_file(self, url, dest_path):
        """下载文件"""
        try:
            subprocess.run(['curl', '-L', '-o', str(dest_path), url], check=True)
            return True
        except subprocess.CalledProcessError:
            return False

    def market_download(self, plugin_author, plugin_name, plugin_version):
        """从Dify市场下载插件"""
        if not (plugin_author and plugin_name and plugin_version):
            print("")
            print(f"Usage: {sys.argv[0]} market [plugin author] [plugin name] [plugin version]")
            print("Example:")
            print(f"\t{sys.argv[0]} market junjiem mcp_sse 0.0.1")
            print(f"\t{sys.argv[0]} market langgenius agent 0.0.9")
            print("")
            sys.exit(1)

        print("From the Dify Marketplace downloading ...")
        
        plugin_package_path = self.CURR_DIR / f"{plugin_author}-{plugin_name}_{plugin_version}.difypkg"
        plugin_download_url = f"{self.MARKETPLACE_API_URL}/api/v1/plugins/{plugin_author}/{plugin_name}/{plugin_version}/download"
        
        print(f"Downloading {plugin_download_url} ...")
        
        if not self.download_file(plugin_download_url, plugin_package_path):
            print("Download failed, please check the plugin author, name and version.")
            sys.exit(1)
        
        print("Download success.")
        self.repackage(str(plugin_package_path))

    def github_download(self, github_repo, release_title, assets_name):
        """从GitHub下载插件"""
        if not (github_repo and release_title and assets_name):
            print("")
            print(f"Usage: {sys.argv[0]} github [Github repo] [Release title] [Assets name (include .difypkg suffix)]")
            print("Example:")
            print(f"\t{sys.argv[0]} github junjiem/dify-plugin-tools-dbquery v0.0.2 db_query.difypkg")
            print(f"\t{sys.argv[0]} github https://github.com/junjiem/dify-plugin-agent-mcp_sse 0.0.1 agent-mcp_see.difypkg")
            print("")
            sys.exit(1)

        print("From the Github downloading ...")
        
        if not github_repo.startswith(self.GITHUB_API_URL):
            github_repo = f"{self.GITHUB_API_URL}/{github_repo}"
        
        plugin_name = assets_name.replace('.difypkg', '')
        plugin_package_path = self.CURR_DIR / f"{plugin_name}-{release_title}.difypkg"
        plugin_download_url = f"{github_repo}/releases/download/{release_title}/{assets_name}"
        
        print(f"Downloading {plugin_download_url} ...")
        
        if not self.download_file(plugin_download_url, plugin_package_path):
            print("Download failed, please check the github repo, release title and assets name.")
            sys.exit(1)
        
        print("Download success.")
        self.repackage(str(plugin_package_path))

    def local_repackage(self, plugin_package_path):
        """对本地插件进行重新打包"""
        if not plugin_package_path:
            print("")
            print(f"Usage: {sys.argv[0]} local [difypkg path]")
            print("Example:")
            print(f"\t{sys.argv[0]} local ./db_query.difypkg")
            print(f"\t{sys.argv[0]} local /root/dify-plugin/db_query.difypkg")
            print("")
            sys.exit(1)
        
        plugin_package_path = Path(plugin_package_path).resolve()
        self.repackage(str(plugin_package_path))

    def repackage(self, package_path):
        """重新打包插件"""
        package_path = Path(package_path)
        package_name_with_extension = package_path.name
        package_name = package_name_with_extension.split('.')[0]
        
        print("Unziping ...")
        self.ensure_unzip_installed()
        
        extract_dir = self.CURR_DIR / package_name
        
        # 解压文件
        with zipfile.ZipFile(package_path, 'r') as zip_ref:
            zip_ref.extractall(extract_dir)
        
        if not extract_dir.exists():
            print("Unzip failed.")
            sys.exit(1)
        
        print("Unzip success.")
        print("Repackaging ...")
        
        os.chdir(extract_dir)
        
        # 下载依赖包
        wheels_dir = extract_dir / "wheels"
        wheels_dir.mkdir(exist_ok=True)
        
        requirements_file = extract_dir / "requirements.txt"
        cmd = [
            "pip", "download",
            *([self.PIP_PLATFORM] if self.PIP_PLATFORM else []),
            "-r", str(requirements_file),
            "-d", str(wheels_dir),
            "--index-url", self.PIP_MIRROR_URL,
            "--trusted-host", "mirrors.aliyun.com"
        ]
        
        try:
            subprocess.run(cmd, check=True)
        except subprocess.CalledProcessError:
            print("Pip download failed.")
            sys.exit(1)
        
        # 修改requirements.txt以包含本地轮子
        # 读取原文件内容
        with open(requirements_file, 'r') as f:
            original_content = f.read()
        
        # 写入新内容：添加--no-index行，然后是原始内容
        with open(requirements_file, 'w') as f:
            f.write("--no-index --find-links=./wheels/\n")
            f.write(original_content)
        
        # 处理忽略文件
        ignore_path = extract_dir / ".difyignore"
        ignore_exists = ignore_path.exists()
        if not ignore_exists:
            ignore_path = extract_dir / ".gitignore"
            ignore_exists = ignore_path.exists()
        
        if ignore_exists:
            # 读取并修改忽略文件，移除wheels目录的条目
            with open(ignore_path, 'r') as f:
                lines = f.readlines()
            
            # 对于Linux和Darwin系统，都需要移除wheels目录的条目
            with open(ignore_path, 'w') as f:
                for line in lines:
                    if not line.strip().startswith("wheels/"):
                        f.write(line)
        
        os.chdir(self.CURR_DIR)
        
        # 设置执行权限并运行打包命令
        cmd_path = self.CURR_DIR / self.CMD_NAME
        cmd_path.chmod(0o755)
        
        output_path = self.CURR_DIR / f"{package_name}-{self.PACKAGE_SUFFIX}.difypkg"
        pack_cmd = [
            str(cmd_path),
            "plugin", "package",
            str(extract_dir),
            "-o", str(output_path),
            "--max-size", "5120"
        ]
        
        try:
            subprocess.run(pack_cmd, check=True)
        except subprocess.CalledProcessError:
            print("Repackage failed.")
            sys.exit(1)
        
        print("Repackage success.")


def print_usage():
    print(f"usage: {sys.argv[0]} [-p platform] [-s package_suffix] {{market|github|local}} [args ...]")
    print("-p platform: python packages' platform. Using for crossing repacking.")
    print("\tFor example: -p manylinux2014_x86_64 or -p manylinux2014_aarch64")
    print("-s package_suffix: The suffix name of the output offline package.")
    print("\tFor example: -s linux-amd64 or -s linux-arm64")
    print("Available subcommands:")
    print("\tmarket [plugin author] [plugin name] [plugin version]")
    print("\tgithub [Github repo] [Release title] [Assets name (include .difypkg suffix)]")
    print("\tlocal [difypkg path]")
    sys.exit(1)


def main():
    # 检查是否有参数
    if len(sys.argv) == 1:
        print_usage()
    
    # 检查是否请求帮助
    if '-h' in sys.argv or '--help' in sys.argv:
        print_usage()
    
    # 手动解析命令行参数
    platform_opt = None
    suffix_opt = None
    i = 1
    while i < len(sys.argv):
        if sys.argv[i] == '-p':
            if i + 1 < len(sys.argv):
                platform_opt = sys.argv[i + 1]
                i += 2
            else:
                print_usage()
        elif sys.argv[i] == '-s':
            if i + 1 < len(sys.argv):
                suffix_opt = sys.argv[i + 1]
                i += 2
            else:
                print_usage()
        elif sys.argv[i].startswith('-'):
            print_usage()
        else:
            break  # 遇到非选项参数，停止解析
        i += 1
    
    # 此时i指向第一个非选项参数（即source）
    if i >= len(sys.argv):
        print_usage()
    
    source = sys.argv[i]
    args = sys.argv[i+1:]  # 剩余参数
    
    # 初始化重包器
    repackage_tool = PluginRepackager()
    
    # 设置平台和后缀
    if platform_opt:
        repackage_tool.PIP_PLATFORM = f"--platform {platform_opt} --only-binary=:all:"
    if suffix_opt:
        repackage_tool.PACKAGE_SUFFIX = suffix_opt
    
    # 根据源类型调用相应函数
    if source == 'market':
        if len(args) < 3:
            print("")
            print(f"Usage: {sys.argv[0]} market [plugin author] [plugin name] [plugin version]")
            print("Example:")
            print(f"\t{sys.argv[0]} market junjiem mcp_sse 0.0.1")
            print(f"\t{sys.argv[0]} market langgenius agent 0.0.9")
            print("")
            sys.exit(1)
        repackage_tool.market_download(args[0], args[1], args[2])
    elif source == 'github':
        if len(args) < 3:
            print("")
            print(f"Usage: {sys.argv[0]} github [Github repo] [Release title] [Assets name (include .difypkg suffix)]")
            print("Example:")
            print(f"\t{sys.argv[0]} github junjiem/dify-plugin-tools-dbquery v0.0.2 db_query.difypkg")
            print(f"\t{sys.argv[0]} github https://github.com/junjiem/dify-plugin-agent-mcp_sse 0.0.1 agent-mcp_see.difypkg")
            print("")
            sys.exit(1)
        repackage_tool.github_download(args[0], args[1], args[2])
    elif source == 'local':
        if len(args) < 1:
            print("")
            print(f"Usage: {sys.argv[0]} local [difypkg path]")
            print("Example:")
            print(f"\t{sys.argv[0]} local ./db_query.difypkg")
            print(f"\t{sys.argv[0]} local /root/dify-plugin/db_query.difypkg")
            print("")
            sys.exit(1)
        repackage_tool.local_repackage(args[0])
    else:
        print_usage()


if __name__ == "__main__":
    main()