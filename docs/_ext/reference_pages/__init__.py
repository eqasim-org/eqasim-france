"""Reading the pipeline and writing the reference pages, for
docs/_ext/reference_generator.py:

- settings.py: the constants (folders of stages, files read, URL of the code...);
- model.py: what is known about the stages, the options and the output files;
- pipeline.py: reading the code of the stages and of the utility modules;
- config_file.py: reading config_full.yml: the descriptions of the options, in its
  comments, and the stages of the run section;
- outputs.py: reading docs/_ext/outputs.yml and pairing it with what the code writes;
- texts.py: reading the texts written by hand, in docs/_ext/texts/;
- markup.py: links and Markdown formatting;
- lineage.py: writing the lineage of a column;
- pages.py: the pages of the folders of stages, of the options and of the configuration;
- output_pages.py: the pages of the output files;
- checks.py: the consistency checks.
"""
