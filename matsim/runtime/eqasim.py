"""
Builds the eqasim-java jar (module `ile_de_france`) that runs the MATSim tools
and simulations of the pipeline.

By default, the stage clones `eqasim_repository` on branch `eqasim_branch`,
checks out `eqasim_commit` and builds the jar with Maven (profile `standalone`,
tests skipped). If `eqasim_path` points to a local eqasim-java folder, its
already built `ile_de_france/target/ile_de_france-<eqasim_version>.jar` is
copied instead. Other stages call the `run` function of this module to execute
an eqasim-java class with this jar on the class path.

Output: the path of the jar relative to the stage cache directory,
`eqasim-java/ile_de_france/target/ile_de_france-<eqasim_version>.jar`.
"""

import os, os.path, shutil

import matsim.runtime.git as git
import matsim.runtime.java as java
import matsim.runtime.maven as maven

DEFAULT_EQASIM_VERSION = "2.2.0"
DEFAULT_EQASIM_BRANCH = "main"
DEFAULT_EQASIM_COMMIT = "fc85693"

def configure(context):
    git.configure(context)
    java.configure(context)
    maven.configure(context)

    context.config("eqasim_version", DEFAULT_EQASIM_VERSION)
    context.config("eqasim_branch", DEFAULT_EQASIM_BRANCH)
    context.config("eqasim_commit", DEFAULT_EQASIM_COMMIT)
    context.config("eqasim_repository", "https://github.com/eqasim-org/eqasim-java.git")
    context.config("eqasim_path", "")
    context.config("eqasim_tag", None)

def run(context, command, arguments, cwd = None):
    # Make sure there is a dependency
    jar_path = context.stage("matsim.runtime.eqasim")
    jar_path = "{}/{}".format(context.path("matsim.runtime.eqasim"), jar_path)
    java.run(context, command, arguments, jar_path, cwd=cwd)

def execute(context):
    version = context.config("eqasim_version")

    # Normal case: we clone eqasim
    if context.config("eqasim_path") == "":
        # Clone repository and checkout version
        branch = context.config("eqasim_branch")

        git.run(context, [
            "clone", "--single-branch", "-b", branch,
            context.config("eqasim_repository"), "eqasim-java"
        ])

        # Select the configured commit or tag
        commit = context.config("eqasim_commit")

        git.run(context, [
            "checkout", commit
        ], cwd = "{}/eqasim-java".format(context.path()))

        # Build eqasim
        maven.run(context, ["-Pstandalone", "--projects", "ile_de_france", "--also-make", "package", "-DskipTests=true"], cwd = "%s/eqasim-java" % context.path())

        if not os.path.exists("{}/eqasim-java/ile_de_france/target/ile_de_france-{}.jar".format(context.path(), version)):
            raise RuntimeError("The JAR was not created correctly. Wrong eqasim_version specified?")

    # Special case: We provide the jar directly. This is mainly used for
    # creating input to unit tests of the eqasim-java package.
    else:
        os.makedirs("%s/eqasim-java/ile_de_france/target" % context.path())
        shutil.copy(
            "%s/ile_de_france/target/ile_de_france-%s.jar" % (context.config("eqasim_path"), version),
            "%s/eqasim-java/ile_de_france/target/ile_de_france-%s.jar" % (context.path(), version)
        )

    return "eqasim-java/ile_de_france/target/ile_de_france-%s.jar" % version

def validate(context):
    git.validate(context)
    java.validate(context)
    maven.validate(context)

    path = context.config("eqasim_path")

    if path == "":
        return True

    if not os.path.exists(path):
        raise RuntimeError("Cannot find eqasim at: %s" % path)

    if context.config("eqasim_tag") is None:
        if context.config("eqasim_commit") is None:
            raise RuntimeError("Either eqasim commit or tag must be defined")

    if (context.config("eqasim_tag") is None) == (context.config("eqasim_commit") is None):
        raise RuntimeError("Eqasim commit and tag must not be defined at the same time")

    return os.path.getmtime(path)
