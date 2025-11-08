from setuptools import setup, find_packages

# Read README if it exists
try:
    with open("README.md", "r", encoding="utf-8") as fh:
        long_description = fh.read()
except FileNotFoundError:
    long_description = "A CLI-based background job queue system"

setup(
    name="queuectl",
    version="0.1.0",
    author="Your Name",
    author_email="your.email@example.com",
    description="A CLI-based background job queue system",
    long_description=long_description,
    long_description_content_type="text/markdown" if long_description.endswith('.md') else "text/plain",
    url="https://github.com/yourusername/queuectl",
    packages=find_packages(),
    python_requires=">=3.8",
    install_requires=[],  # We'll add dependencies as we need them
    entry_points={
        "console_scripts": [
            "queuectl=queuectl.cli:main",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
    ],
)
