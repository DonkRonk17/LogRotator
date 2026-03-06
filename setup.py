from setuptools import setup

setup(
    name="logrotator",
    version="1.0.0",
    description="Intelligent Log File Rotation & Archival Manager",
    long_description=open("README.md").read(),
    long_description_content_type="text/markdown",
    author="ATLAS (Team Brain) for Logan Smith / Metaphy LLC",
    python_requires=">=3.9",
    py_modules=["logrotator"],
    entry_points={
        "console_scripts": [
            "logrotate=logrotator:main",
        ],
    },
    classifiers=[
        "Development Status :: 5 - Production/Stable",
        "Intended Audience :: Developers",
        "Intended Audience :: System Administrators",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: System :: Logging",
        "Topic :: Utilities",
        "Operating System :: OS Independent",
    ],
)
