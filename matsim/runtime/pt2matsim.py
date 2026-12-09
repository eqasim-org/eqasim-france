"""
Builds the pt2matsim jar, used to create the MATSim road network and to map the
public transport schedule onto it.

The stage clones the `matsim-org/pt2matsim` GitHub repository on branch
`pt2matsim_branch`, builds the shaded jar with Maven and checks it by
generating a default OSM configuration (`test_config.xml`). Other stages call
the `run` function of this module to execute a pt2matsim class.

Output: the path of the jar relative to the stage cache directory,
`pt2matsim/target/pt2matsim-<pt2matsim_version>-shaded.jar`.
"""

import os, os.path

import matsim.runtime.git as git
import matsim.runtime.java as java
import matsim.runtime.maven as maven

def configure(context):
    git.configure(context)
    java.configure(context)
    maven.configure(context)

    context.config("pt2matsim_version", "26.12.1")
    context.config("pt2matsim_branch", "v26.12.1")

def run(context, command, arguments, vm_arguments=[]):
    # Make sure there is a dependency
    jar_path = context.stage("matsim.runtime.pt2matsim")
    jar_path = "{}/{}".format(context.path("matsim.runtime.pt2matsim"), jar_path)
    java.run(context, command, arguments, jar_path, vm_arguments)

def execute(context):
    version = context.config("pt2matsim_version")
    branch = context.config("pt2matsim_branch")

    # Clone repository and checkout version
    git.run(context, [
        "clone", "https://github.com/matsim-org/pt2matsim.git",
        "--branch", branch,
        "--single-branch", "pt2matsim",
        "--depth", "1"
    ])

    # Build pt2matsim
    maven.run(context, ["package", "-Dskip.surefire.tests=True"], cwd = "%s/pt2matsim" % context.path())
    jar_path = "pt2matsim/target/pt2matsim-{}-shaded.jar".format(version)

    # Test pt2matsim
    java.run(context, "org.matsim.pt2matsim.run.CreateDefaultOsmConfig", [
        "test_config.xml"
    ], "{}/{}".format(context.path(), jar_path))

    assert os.path.exists("%s/test_config.xml" % context.path())
    return jar_path

def validate(context):
    git.validate(context)
    java.validate(context)
    maven.validate(context)
