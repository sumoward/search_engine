% rebase('base.tpl', title=('Results for ' + query) if query else 'Search', query=query, show_search_bar=True)
% if error:
<p class="error" role="alert">{{error}}</p>
% elif not results:
<p>No documents match <strong>{{query}}</strong>. Try different words or <a href="/documents/new">add a document</a>.</p>
% else:
<p class="muted">{{len(results)}} result{{'' if len(results) == 1 else 's'}} for <strong>{{query}}</strong></p>
<ol class="results">
  % for item in results:
  % doc = item['result'].document
  <li>
    <h2>
      % if doc.url:
      <a href="{{doc.url}}" rel="noopener noreferrer nofollow">{{doc.title}}</a>
      % else:
      {{doc.title}}
      % end
    </h2>
    % if doc.url:
    <div class="url">{{doc.url}}</div>
    % end
    <p class="snippet">
% for text, matched in item['snippet']:
% if matched:
<mark>{{text}}</mark>\\
% else:
{{text}}\\
% end
% end
</p>
  </li>
  % end
</ol>
% end
