from setuptools import setup, find_packages

setup(
    name="adoc-openlineage-auth",
    version="1.0.0",
    packages=find_packages(),
    install_requires=[
        "requests",
        "apache-airflow-providers-openlineage"
    ],
)