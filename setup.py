"""
setup.py
========
Package configuration for the a2a library.
"""

from setuptools import setup, find_packages

with open("README.md", encoding="utf-8") as f:
    long_description = f.read()

with open("requirements.txt") as f:
    install_requires = [
        line.strip()
        for line in f
        if line.strip() and not line.startswith("#")
    ]

setup(
    name="a2a-protocol",
    version="1.0.0",
    author="Muhammad Umer",
    author_email="umerhayat282@gmail.com",
    description="A production-quality Python implementation of the Agent-to-Agent (A2A) protocol.",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/therealumerhayat/a2a-python-protocol",
    packages=find_packages(exclude=["tests*", "examples*"]),
    python_requires=">=3.10",
    install_requires=install_requires,
    classifiers=[
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Framework :: FastAPI",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "Intended Audience :: Developers",
    ],
    entry_points={
        "console_scripts": [
            "a2a-server=server.app:main",
        ],
    },
)
