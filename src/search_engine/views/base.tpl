<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{title}} · Search Engine</title>
  <link rel="stylesheet" href="/static/style.css">
</head>
<body>
  <header class="site-header">
    <a class="brand" href="/">Search Engine</a>
    % if defined('show_search_bar') and show_search_bar:
    <form class="search-bar" action="/search" method="get" role="search">
      <input type="search" name="q" value="{{query}}" aria-label="Search" maxlength="{{get('max_query_length', 200)}}" required>
      <button type="submit">Search</button>
    </form>
    % end
    <nav><a href="/documents/new">Add document</a></nav>
  </header>
  <main>
    {{!base}}
  </main>
  <footer class="site-footer">Built with Bottle and MongoDB</footer>
</body>
</html>
