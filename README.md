# gcp-data-product-template
Data Platform Owned Repository for Creating Data Products.

To use this repo:
1. Navigate to Actions and click the `Create & Configure Repo` Action.
2. Click `Run workflow` and populate the input form according to your new product.
3. Run the workflow and this will create your new repo and configure it according to your inputs.
4. Navigate to the README.md file in your new data product repo to find instructions in how to deploy your data product

## Module Updates

The latest versions of all modules are pulled using the modules.yaml file. To add additional modules to the template follow these three steps:

1. Add the title, repository and folder path (if exists) to modules.yaml
```
title:
  repo: ITV/tf-gcp-data-repository
  path: ""
```
2. for either core or data_access edit the main.core.tf.j2 or main.data_access.tf.j2 and add the the module in this format
```
module "title" {
  source = "{{ modules.title.source }}"
}
```
3. Any additional variables will have to be added to 'template' directly, either 
* infrastructure/terraform/core/variables.tf
* infrastructure/terraform/data_access/variables.tf

This will auto-generate the latest versions for each module, and duplicate the modules "examples" to the new repo's README.md.

NOTE: versions can be pinned in modules.yaml using the "pinned:" selector.


