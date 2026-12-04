import pandas as pd

from jasentool.who import WHO


def test_read_files_reads_the_catalogue_workbook(tmp_path):
    gff = tmp_path / "h37rv.gff"
    gff.write_text("chr\tsrc\tgene\t1\t9\t.\t+\t.\tName=rpoB;locus_tag=Rv0667\n")
    fasta = tmp_path / "h37rv.fasta"
    fasta.write_text("ACGT\nTTTT\n")
    workbook = tmp_path / "catalogue.xlsx"
    expected = pd.DataFrame({"drug": ["RIF"], "variant": ["rpoB_S450L"]})
    expected.to_excel(workbook, sheet_name="Catalogue_master_file", startrow=2, index=False)

    annotations, catalogue, h37rv = WHO().read_files(gff, workbook, fasta)

    assert annotations["attributes"].tolist() == ["Name=rpoB;locus_tag=Rv0667"]
    pd.testing.assert_frame_equal(catalogue, expected)
    assert h37rv == "ACGTTTTT"
