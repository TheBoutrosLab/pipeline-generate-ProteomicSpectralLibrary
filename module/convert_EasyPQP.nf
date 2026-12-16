/** Extract PSM metadata and experimental peaks from one identified mzML run. */
process convert_EasyPQP {
    container params.docker_image_easypqp

    publishDir path: "${params.output_dir_base}/intermediate/EasyPQP/${sample_name}",
        mode: 'copy',
        enabled: params.save_intermediate_files,
        pattern: '*pkl'

    input:
        tuple val(sample_name), val(fraction_id), path(id_files), path(mzml)

    output:
        tuple val(sample_name), val(fraction_id),
            path("${mzml.baseName}.psmpkl"),
            path("${mzml.baseName}.peakpkl"),
            emit: converted

    script:
        // EasyPQP expects one Python list literal for all ranks of this acquisition.
        def files = id_files instanceof List ? id_files : [id_files]
        def inputs = groovy.json.JsonOutput.toJson(files.collect { it.name }.sort())
            .replace("'", "'\"'\"'")
        """
        set -euo pipefail
        easypqp convert \\
            --pepxml '${inputs}' \\
            --spectra "${mzml}" \\
            --psms "${mzml.baseName}.psmpkl" \\
            --peaks "${mzml.baseName}.peakpkl"
        """
}
