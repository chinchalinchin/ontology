from setuptools import setup, Extension
from Cython.Build import cythonize

# Homebrew paths for both Apple Silicon (/opt/homebrew) and Intel (/usr/local)
include_dirs = [
    "/opt/homebrew/include",
    "/opt/homebrew/include/SDL2",
    "/usr/local/include",
    "/usr/local/include/SDL2",
]
library_dirs = [
    "/opt/homebrew/lib", 
    "/usr/local/lib"
]
sdl_common = {
    "include_dirs": include_dirs,
    "library_dirs": library_dirs,
}

ext_modules = [
    Extension(
        "libs.audio.mixer",
        sources=["src/libs/audio/mixer.pyx"],
        libraries=["SDL2", "SDL2_mixer"],
        **sdl_common,
    ),
    Extension(
        "libs.core.models",
        sources=["src/libs/core/models.pyx"],
    ),
    Extension(
        "libs.core.input",
        sources=["src/libs/core/input.pyx"],
        libraries=["SDL2"],
        **sdl_common,
    ),
    Extension(
        "libs.core.math.geometry",
        sources=["src/libs/core/math/geometry.pyx"],
    ),
    Extension(
        "libs.core.math.space",
        sources=["src/libs/core/math/space.pyx"],
    ),
    Extension(
        "libs.core.math.paths",
        sources=["src/libs/core/math/paths.pyx"],
    ),
    Extension(
        "libs.core.physics.collisions",
        sources=["src/libs/core/physics/collisions.pyx"],
    ),
        Extension(
        "libs.core.physics.gravity",
        sources=["src/libs/core/physics/gravity.pyx"],
    ),
    Extension(
        "libs.core.physics.collisions",
        sources=["src/libs/core/physics/motion.pyx"],
    ),
        Extension(
        "libs.core.physics.navigation",
        sources=["src/libs/core/physics/navigation.pyx"],
    ),
    Extension(
        "libs.core.physics.queries",
        sources=["src/libs/core/physics/queries.pyx"],
    ),
    Extension(
        "libs.graphics.render",
        sources=["src/libs/graphics/render.pyx"],
        libraries=["SDL2", "SDL2_image", "SDL2_ttf"],
        **sdl_common,
    ),
    Extension(
        "libs.graphics.registry",
        sources=["src/libs/graphics/registry.pyx"],
        libraries=["SDL2", "SDL2_image", "SDL2_ttf"],
        **sdl_common,
    ),
]

setup(
    name="Ontology Cython Libraries",
    package_dir={"": "src"}, # Maps the root package namespace to the src/ directory
    ext_modules=cythonize(
        ext_modules, 
        include_path=["src"],
        compiler_directives={
            'language_level': "3",
        }
    ),
)