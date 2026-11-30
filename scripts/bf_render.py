"""Cycles and colour settings stored in the .blend."""
import bpy

import bf_layout as L

FINAL_SAMPLES = 64


def build():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.device = "GPU"
    cy.samples = FINAL_SAMPLES
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.035
    cy.adaptive_min_samples = 16
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    cy.denoising_prefilter = "ACCURATE"
    cy.denoising_use_gpu = True
    cy.max_bounces = 7
    cy.diffuse_bounces = 3
    cy.glossy_bounces = 3
    cy.transmission_bounces = 7
    cy.transparent_max_bounces = 96
    cy.volume_bounces = 0
    cy.sample_clamp_indirect = 6.0
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.use_light_tree = True
    cy.filter_width = 1.4
    cy.seed = 3
    cy.use_animated_seed = False      # a fixed seed halves the frame-to-frame boil on still surfaces
    # faint glows (spray, smoke, lit windows) are looks, not light sources: do not importance-sample them
    for mat in bpy.data.materials:
        mat.cycles.emission_sampling = "NONE"
    cy.blur_glossy = 0.6
    r = sc.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 960, 100
    r.fps = L.FPS
    r.use_persistent_data = True
    r.use_motion_blur = True
    r.motion_blur_shutter = 0.4
    r.film_transparent = False
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    r.image_settings.compression = 15
    vs = sc.view_settings
    vs.view_transform = "AgX"
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            vs.look = look
            break
        except TypeError:
            continue
    vs.exposure = 0.15
    vs.gamma = 1.0
    sc.display_settings.display_device = "sRGB"
