/** Split a scored run by approved MSFragger rank, passing unranked runs through. */
process split_idXML_by_rank {
    container params.docker_image_easypqp
    containerOptions params.project_script_mount_options

    publishDir(
        path: "${params.output_dir_base}/intermediate/EasyPQP/${sample_name}",
        mode: 'copy',
        enabled: params.save_intermediate_files,
        pattern: 'prepared/*_rank*[0-9].idXML',
        saveAs: { name -> new File(name).name }
    )

    input:
        tuple(
            val(sample_name),
            val(fraction_id),
            path(id_file),
            path(mzml)
        )
        path(psm_tsv)

    output:
        tuple(
            val(sample_name),
            val(fraction_id),
            path('prepared/*.idXML'),
            path(mzml),
            emit: prepared
        )

    script:
        """
        set -euo pipefail
        python3 "${projectDir}/src/SplitIdXMLByRank.py" \\
            --input "${id_file}" \\
            --output-dir prepared \\
            --run "${mzml.baseName}" \\
            --psm-tsv "${psm_tsv}"
        """
}
