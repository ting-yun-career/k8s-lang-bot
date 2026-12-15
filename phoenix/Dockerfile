# Demo only: fill in the login form. Phoenix has no setting for this, so edit its built web page.
FROM arizephoenix/phoenix:version-23.0.0
# The build fails if a new Phoenix version changes the form, so this cannot break unnoticed.
RUN ["python", "-c", "import pathlib, phoenix\nold = 'defaultValues:{email:``,password:``}'\nnew = 'defaultValues:{email:`admin@localhost`,password:`1234`}'\nfiles = [p for p in pathlib.Path(phoenix.__file__).parent.glob('server/static/assets/*.js') if old in p.read_text()]\nassert len(files) == 1 and files[0].read_text().count(old) == 1, files\nfiles[0].write_text(files[0].read_text().replace(old, new))"]
